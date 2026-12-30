"""Credits issued before the invoice they reduce."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credit_before_issue
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, issued_on: date) -> None:
    """One issued invoice with whatever issue day it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=date(2026, 4, 14),
            minutes_billed=600,
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_credit(database: Database, *, credit_id: str, invoice_id: str, issued_on: date) -> None:
    """One reduction of what the invoice asks for."""
    credit_store.insert(
        database,
        CreditNote(
            id=credit_id,
            invoice_id=invoice_id,
            amount_cents=2_000,
            reason="visit not delivered",
            issued_on=issued_on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_credit_issued_before_the_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-K1", issued_on=date(2026, 3, 12))
    a_credit(database, credit_id="cr_a", invoice_id="inv_a", issued_on=date(2026, 3, 4))

    report = credit_before_issue.credit_before_issue(database, **WINDOW)

    assert [row.credit_id for row in report.rows] == ["cr_a"]
    assert report.rows[0].days_early == 8
    assert report.amount_cents == 2_000


def test_a_credit_issued_after_the_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-K2", issued_on=date(2026, 3, 4))
    a_credit(database, credit_id="cr_b", invoice_id="inv_b", issued_on=date(2026, 3, 12))

    assert credit_before_issue.credit_before_issue(database, **WINDOW).rows == ()


def test_a_credit_issued_on_the_invoice_day_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-K3", issued_on=date(2026, 3, 7))
    a_credit(database, credit_id="cr_c", invoice_id="inv_c", issued_on=date(2026, 3, 7))

    assert credit_before_issue.credit_before_issue(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "credit-before-issue", "--from", "2026-03-01", "--to", "2026-03-31"
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "credit-before-issue",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "credit_id,number,funder_reference,amount_cents,issued_on,invoice_issued_on"
    )
