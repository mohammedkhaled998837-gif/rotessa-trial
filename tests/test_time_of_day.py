"""What the care looks like across the day.

The bands wrap, so the small hours belong to the night round, and a cancelled visit says
nothing about the shape of the day because nobody went.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import time_of_day
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_at(
    database: Database,
    *,
    starts_at: int,
    minutes: int = 60,
    state: VisitState = VisitState.COMPLETED,
) -> None:
    """A visit whose booked window starts at a minute of the day."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{starts_at}_{state.value}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None if state is VisitState.PLANNED else CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=starts_at,
            window_end_minute=starts_at + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=state,
            started_at=None,
            completed_at=None,
            minutes_delivered=minutes if state is VisitState.COMPLETED else None,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_small_hours_belong_to_the_night(database: Database, seeded: None) -> None:
    a_visit_at(database, starts_at=3 * 60)

    shape = time_of_day.time_of_day(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    night = next(band for band in shape.bands if band.band == "night")
    assert (night.visits, night.minutes) == (1, 60)


def test_every_band_keeps_its_row(database: Database, seeded: None) -> None:
    shape = time_of_day.time_of_day(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [band.band for band in shape.bands] == ["night", "morning", "afternoon", "evening"]
    assert shape.visits == 0
    assert shape.share_bp(shape.bands[0]) == 0


def test_the_share_is_of_the_minutes_delivered(database: Database, seeded: None) -> None:
    a_visit_at(database, starts_at=8 * 60, minutes=180)
    a_visit_at(database, starts_at=13 * 60, minutes=60)

    shape = time_of_day.time_of_day(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    morning = next(band for band in shape.bands if band.band == "morning")
    assert shape.share_bp(morning) == 7_500


def test_a_cancelled_visit_is_not_demand(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), state=VisitState.CANCELLED)

    shape = time_of_day.time_of_day(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert shape.visits == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        time_of_day.time_of_day(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "time-of-day", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["band"] for row in rows] == ["night", "morning", "afternoon", "evening"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "time-of-day", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "band,visits,minutes,share_bp"
    assert len(out.splitlines()) == 5
