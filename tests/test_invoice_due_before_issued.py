"""Invoices that fall due before they were issued."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_due_before_issued
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, number: str, issued_on: date, due_on: date) -> None:
    """One invoice with its own issue and due dates."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=due_on,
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


def test_an_invoice_due_before_it_was_issued_is_listed(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        number="INV-A10",
        issued_on=date(2026, 1, 20),
        due_on=date(2026, 1, 15),
    )

    report = invoice_due_before_issued.invoice_due_before_issued(database, **WINDOW)

    assert [row.invoice_reference for row in report.rows] == ["INV-A10"]
    assert report.rows[0].days_backwards == 5


def test_an_invoice_due_after_it_was_issued_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        number="INV-A11",
        issued_on=date(2026, 1, 15),
        due_on=date(2026, 2, 14),
    )

    assert invoice_due_before_issued.invoice_due_before_issued(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_due_before_issued.invoice_due_before_issued(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "invoice-due-before-issued", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "invoice-due-before-issued",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_reference,funder_reference,issued_on,due_on,days_backwards,claimed"
    )
