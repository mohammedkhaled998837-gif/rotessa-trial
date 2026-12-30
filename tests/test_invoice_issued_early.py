"""Invoices issued before their billing period ended."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_issued_early
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(
    database: Database, *, invoice_id: str, number: str, issued_on: date, period_end: date
) -> None:
    """One invoice for a period, issued on whatever day it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=period_end,
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=date(2026, 2, 20),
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


def test_an_invoice_issued_before_the_period_closed_is_listed(
    database: Database, seeded: None
) -> None:
    an_invoice(
        database,
        invoice_id="inv_1",
        number="INV-950",
        issued_on=date(2026, 1, 10),
        period_end=date(2026, 1, 14),
    )

    report = invoice_issued_early.invoice_issued_early(database, **WINDOW)

    assert [row.invoice_reference for row in report.rows] == ["INV-950"]
    assert report.rows[0].days_early == 4
    assert report.amount_cents == 12_000


def test_an_invoice_issued_after_the_period_closed_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(
        database,
        invoice_id="inv_2",
        number="INV-951",
        issued_on=date(2026, 1, 16),
        period_end=date(2026, 1, 14),
    )

    assert invoice_issued_early.invoice_issued_early(database, **WINDOW).rows == ()


def test_a_void_invoice_is_not_read(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_3",
        number="INV-952",
        issued_on=date(2026, 1, 10),
        period_end=date(2026, 1, 14),
    )
    billing_store.update_invoice(database, "inv_3", {"state": str(InvoiceState.VOID)})

    assert invoice_issued_early.invoice_issued_early(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_issued_early.invoice_issued_early(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "invoice-issued-early", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "invoice-issued-early",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_reference,funder_reference,issued_on,period_end,days_early,claimed"
    )
