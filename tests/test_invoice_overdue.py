"""Which invoices are past their due day.

An invoice counts when its due day is on or before the day the report is run and money is still due.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_overdue
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, suffix: str, due_on: date, total_cents: int = 24_000) -> None:
    """One issued invoice due on a day."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_late_{suffix}",
            number=f"INV-97{suffix}",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 31),
            due_on=due_on,
            minutes_billed=600,
            subtotal_cents=total_cents,
            tax_cents=0,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_an_invoice_past_its_due_day_is_named_with_its_wait(
    database: Database, seeded: None
) -> None:
    an_invoice(database, suffix="1", due_on=date(2026, 1, 15))

    report = invoice_overdue.invoice_overdue(database, as_of=date(2026, 2, 14))

    assert report.invoices == 1
    assert report.due_cents == 24_000
    assert report.rows[0].days_late == 30
    assert report.funders == 1


def test_an_invoice_not_yet_due_is_not_counted(database: Database, seeded: None) -> None:
    an_invoice(database, suffix="2", due_on=date(2026, 3, 31))

    report = invoice_overdue.invoice_overdue(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.worst_days_late == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-overdue", "--as-of", "2026-02-14")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-overdue", "--as-of", "2026-02-14", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "number,funder_reference,due_on,due_cents,days_late"
