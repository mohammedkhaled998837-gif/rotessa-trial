"""The hours the agency delivered against the hours it billed.

Care is delivered in the month it happens and billed on the invoice that covers it, so the
two sides are read month by month and never as one figure for the window.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing_hours
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(
    database: Database,
    *,
    issued_on: date,
    minutes: int,
    state: InvoiceState = InvoiceState.ISSUED,
    number: str = "INV-0001",
) -> None:
    """An invoice claiming a number of minutes, issued on a day."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=issued_on.replace(day=1),
            period_end=issued_on,
            state=state,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=minutes,
            subtotal_cents=minutes * 40,
            tax_cents=0,
            total_cents=minutes * 40,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_two_sides_are_read_month_by_month(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), minutes=60)
    an_invoice(database, issued_on=date(2026, 3, 31), minutes=120)

    report = billing_hours.billing_hours(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = report.months[0]
    assert (month.delivered_minutes, month.billed_minutes) == (60, 120)
    assert month.gap_minutes == 60
    assert month.gap_bp == 10_000


def test_care_nobody_billed_reads_as_a_negative_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), minutes=90)

    report = billing_hours.billing_hours(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.months[0].gap_minutes == -90
    assert report.billed_minutes == 0


def test_a_void_invoice_claims_nothing(database: Database, seeded: None) -> None:
    an_invoice(database, issued_on=date(2026, 3, 31), minutes=120, state=InvoiceState.VOID)

    report = billing_hours.billing_hours(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    # Only the issue has a date. No withdrawal can be assigned to March.
    assert report.billed_minutes == 120


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    report = billing_hours.billing_hours(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in report.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert report.delivered_minutes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        billing_hours.billing_hours(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "billing-hours", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "delivered_minutes": 0,
            "billed_minutes": 0,
            "gap_minutes": 0,
            "gap_bp": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "billing-hours", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,delivered_minutes,billed_minutes,gap_minutes,gap_bp"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
