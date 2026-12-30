"""The size of the invoices an agency issues.

The invoices are read by the month they were issued in, and a void invoice is left out
because the funder never saw it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_size
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(
    database: Database,
    *,
    number: str,
    amount_cents: int,
    issued_on: date = date(2026, 3, 15),
    state: InvoiceState = InvoiceState.ISSUED,
) -> None:
    """One invoice issued on a day."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 15),
            state=state,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_month_adds_up_its_invoices(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", amount_cents=24_000)
    an_invoice(database, number="INV-0002", amount_cents=12_000, issued_on=date(2026, 3, 20))

    report = invoice_size.invoice_size(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = report.months[0]
    assert (month.invoices, month.billed_cents) == (2, 36_000)
    assert month.average_cents == 18_000
    assert month.largest_cents == 24_000


def test_a_void_invoice_is_not_an_invoice(database: Database, seeded: None) -> None:
    an_invoice(database, number="INV-0001", amount_cents=24_000, state=InvoiceState.VOID)

    report = invoice_size.invoice_size(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.invoices == 1
    assert report.months[0].average_cents == 24_000


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    report = invoice_size.invoice_size(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in report.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert report.billed_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_size.invoice_size(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-size", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "invoices": 0,
            "billed_cents": 0,
            "average_cents": 0,
            "largest_cents": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "invoice-size", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,invoices,billed_cents,average_cents,largest_cents"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
