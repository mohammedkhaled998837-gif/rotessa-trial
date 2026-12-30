"""Funders billed twice for the same period."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_duplicate_period
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, invoice_id: str, number: str, state: InvoiceState) -> None:
    """One invoice for the same fortnight, in whatever state it reached."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=state,
            issued_on=date(2026, 1, 15),
            due_on=date(2026, 2, 14),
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


def test_two_live_invoices_for_one_period_are_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-100", state=InvoiceState.ISSUED)
    an_invoice(database, invoice_id="inv_b", number="INV-101", state=InvoiceState.ISSUED)

    report = invoice_duplicate_period.invoice_duplicate_period(database)

    assert report.periods == 1
    assert report.rows[0].funder_reference == "FUN-001"
    assert report.rows[0].invoices == 2
    assert "INV-100" in report.rows[0].numbers and "INV-101" in report.rows[0].numbers
    assert report.extra_invoices == 1


def test_a_void_invoice_does_not_make_a_duplicate(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-102", state=InvoiceState.ISSUED)
    an_invoice(database, invoice_id="inv_d", number="INV-103", state=InvoiceState.VOID)

    assert invoice_duplicate_period.invoice_duplicate_period(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "invoice-duplicate-period"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-duplicate-period", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,period_start,period_end,invoices,numbers,claimed"
    )
