"""What an hour of delivered care cost in pay, month by month.

The pay is the runs whose period starts in the month and the care is the visits delivered in
it, so a month with no delivered care has no hour to give.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import pay_per_delivered_hour
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_pay_line(database: Database, *, amount_cents: int, minutes: int) -> None:
    """One live pay line for the month."""
    pay_line_store.insert_pay_line(
        database,
        PayLine(
            id="pay_1",
            carer_id=CARER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 7),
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


def test_the_hour_is_pay_over_delivered_care(database: Database, seeded: None) -> None:
    a_pay_line(database, amount_cents=15_000, minutes=600)
    a_delivered_visit(database, minutes=500)

    report = pay_per_delivered_hour.pay_per_delivered_hour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    month = report.months[0]
    assert (month.pay_cents, month.delivered_minutes) == (15_000, 500)
    assert month.cost_per_hour_cents == 1_800
    assert report.cost_per_hour_cents == 1_800


def test_a_month_with_no_delivered_care_has_no_hour(database: Database, seeded: None) -> None:
    a_pay_line(database, amount_cents=15_000, minutes=600)

    report = pay_per_delivered_hour.pay_per_delivered_hour(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.months[0].cost_per_hour_cents is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        pay_per_delivered_hour.pay_per_delivered_hour(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "pay-per-delivered-hour", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == [
        {
            "month": "2026-03",
            "pay_cents": 0,
            "delivered_minutes": 0,
            "cost_per_hour_cents": None,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "pay-per-delivered-hour",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,pay_cents,delivered_minutes,cost_per_hour_cents"
    assert out.splitlines()[1] == "2026-03,0,0,"
