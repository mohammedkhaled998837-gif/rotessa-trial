"""What an hour of care leaves after the pay, month by month.

The revenue and pay are the margin report's own figures; the hours are the care delivered in
those months, so the three are read against each other.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import margin_per_hour
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, VisitState
from rotessa.store import billing as billing_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, PayLine, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int) -> None:
    """One issued invoice for the month."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 4, 1),
            due_on=date(2026, 5, 1),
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


def a_pay_line(database: Database, *, amount_cents: int, minutes: int) -> None:
    """One live pay line for the month."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id="pay_1",
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            visits=4,
            minutes=minutes,
            amount_cents=amount_cents,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def a_delivered_visit(database: Database, *, minutes: int) -> None:
    """A completed visit with the minutes that were delivered."""
    visit_store.insert(
        database,
        Visit(
            id="vis_1",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=minutes,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_hour_is_the_margin_over_the_delivered_care(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)
    a_pay_line(database, amount_cents=15_000, minutes=600)
    a_delivered_visit(database, minutes=600)

    report = margin_per_hour.margin_per_hour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    month = report.months[0]
    assert (month.revenue_cents, month.cost_cents) == (24_000, 15_000)
    assert month.delivered_minutes == 600
    assert month.margin_per_hour_cents == 900
    assert report.margin_per_hour_cents == 900


def test_a_month_with_no_delivered_care_has_no_hour(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)

    report = margin_per_hour.margin_per_hour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.months[0].margin_per_hour_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        margin_per_hour.margin_per_hour(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "margin-per-hour", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "margin-per-hour", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == [
        "month,revenue_cents,cost_cents,margin_cents,delivered_minutes,margin_per_hour_cents"
    ]
