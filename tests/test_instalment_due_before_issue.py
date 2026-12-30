"""Instalments due before their invoice was issued."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import instalment_due_before_issue
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database
from rotessa.store.records import Instalment, Invoice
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
            due_on=date(2026, 4, 30),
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


def an_instalment(database: Database, *, instalment_id: str, invoice_id: str, due_on: date) -> None:
    """One dated share of an invoice."""
    instalment_store.insert(
        database,
        Instalment(
            id=instalment_id,
            invoice_id=invoice_id,
            sequence=1,
            amount_cents=4_000,
            due_on=due_on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_an_instalment_due_before_the_invoice_was_issued_is_listed(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-I1", issued_on=date(2026, 3, 10))
    an_instalment(database, instalment_id="ins_a", invoice_id="inv_a", due_on=date(2026, 3, 5))

    report = instalment_due_before_issue.instalment_due_before_issue(database, **WINDOW)

    assert [row.instalment_id for row in report.rows] == ["ins_a"]
    assert report.rows[0].days_early == 5
    assert report.amount_cents == 4_000


def test_an_instalment_due_after_the_invoice_was_issued_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-I2", issued_on=date(2026, 3, 2))
    an_instalment(database, instalment_id="ins_b", invoice_id="inv_b", due_on=date(2026, 3, 20))

    assert instalment_due_before_issue.instalment_due_before_issue(database, **WINDOW).rows == ()


def test_an_instalment_due_on_the_issue_day_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-I3", issued_on=date(2026, 3, 8))
    an_instalment(database, instalment_id="ins_c", invoice_id="inv_c", due_on=date(2026, 3, 8))

    assert instalment_due_before_issue.instalment_due_before_issue(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "instalment-due-before-issue",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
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
        "instalment-due-before-issue",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "instalment_id,number,funder_reference,sequence,amount_cents,due_on,issued_on"
    )
