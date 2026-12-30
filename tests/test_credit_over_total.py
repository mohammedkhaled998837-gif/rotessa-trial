"""Invoices credited for more than they ask for."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credit_over_total
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, total_cents: int) -> None:
    """One issued invoice asking for whatever total it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 3, 16),
            minutes_billed=600,
            subtotal_cents=total_cents,
            tax_cents=0,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_credit(database: Database, *, credit_id: str, invoice_id: str, amount_cents: int) -> None:
    """One reduction of what the invoice asks for."""
    credit_store.insert(
        database,
        CreditNote(
            id=credit_id,
            invoice_id=invoice_id,
            amount_cents=amount_cents,
            reason="visit not delivered",
            issued_on=date(2026, 3, 12),
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_credit_past_the_total_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-C1", total_cents=10_000)
    a_credit(database, credit_id="cr_a", invoice_id="inv_a", amount_cents=11_000)

    report = credit_over_total.credit_over_total(database, **WINDOW)

    assert [row.invoice_id for row in report.rows] == ["inv_a"]
    assert report.excess_cents == 1_000


def test_a_credit_under_the_total_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-C2", total_cents=10_000)
    a_credit(database, credit_id="cr_b", invoice_id="inv_b", amount_cents=4_000)

    assert credit_over_total.credit_over_total(database, **WINDOW).rows == ()


def test_a_credit_on_a_void_invoice_is_left_out(database: Database, seeded: None) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_c",
            number="INV-C3",
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.VOID,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 3, 16),
            minutes_billed=600,
            subtotal_cents=10_000,
            tax_cents=0,
            total_cents=10_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    a_credit(database, credit_id="cr_c", invoice_id="inv_c", amount_cents=11_000)

    assert credit_over_total.credit_over_total(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "credit-over-total", "--from", "2026-03-01", "--to", "2026-03-31"
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "credit-over-total", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_id,number,funder_reference,total_cents,credited_cents,excess_cents"
    )
