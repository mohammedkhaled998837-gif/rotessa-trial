"""The paid time between one visit and the next, priced.

The gap is read from the booked windows, because that is what the rota pays for, and priced
at the carer's own rate.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import travel_cost
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit(database: Database, *, starts_at: int, minutes: int, key: str) -> None:
    """A completed visit whose window starts at a minute of the day."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{key}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=starts_at,
            window_end_minute=starts_at + minutes,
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


def test_the_gap_between_two_visits_is_paid_time(database: Database, seeded: None) -> None:
    a_visit(database, starts_at=9 * 60, minutes=60, key="a")
    a_visit(database, starts_at=11 * 60, minutes=60, key="b")

    report = travel_cost.travel_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.carers[0]
    assert (row.days, row.visits, row.gap_minutes) == (1, 2, 60)
    assert row.cost_cents == 1_500
    assert report.cost_cents == 1_500


def test_back_to_back_visits_cost_nothing(database: Database, seeded: None) -> None:
    a_visit(database, starts_at=9 * 60, minutes=60, key="a")
    a_visit(database, starts_at=10 * 60, minutes=60, key="b")

    report = travel_cost.travel_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.carers[0].gap_minutes == 0
    assert report.cost_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        travel_cost.travel_cost(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "travel-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "travel-cost", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No carer worked in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "travel-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["carer,name,days,visits,gap_minutes,cost_cents"]
