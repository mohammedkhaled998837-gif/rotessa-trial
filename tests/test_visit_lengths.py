"""How long the visits an agency delivers actually are.

The length counted is the one the visit was booked for, because that is what the plan sold
and what the funder is billed for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_lengths
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, minutes: int, day_on: date = date(2026, 3, 2)) -> None:
    """A completed visit booked for a length."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{day_on.isoformat()}_{minutes}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=day_on,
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


def test_a_short_visit_lands_in_its_own_band(database: Database, seeded: None) -> None:
    a_visit_of(database, minutes=15)
    a_visit_of(database, minutes=30, day_on=date(2026, 3, 3))

    shape = visit_lengths.visit_lengths(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    counted = {band.band: band.visits for band in shape.bands}
    assert counted["under 30"] == 1
    assert counted["30 to 44"] == 1
    assert shape.visits == 2


def test_a_long_visit_is_open_ended(database: Database, seeded: None) -> None:
    a_visit_of(database, minutes=240)

    shape = visit_lengths.visit_lengths(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert visit_lengths.band_of(240) == "90 and over"
    assert shape.minutes == 240


def test_every_band_keeps_its_row(database: Database, seeded: None) -> None:
    shape = visit_lengths.visit_lengths(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [band.band for band in shape.bands] == [
        "under 30",
        "30 to 44",
        "45 to 59",
        "60 to 89",
        "90 and over",
    ]
    assert shape.share_bp(shape.bands[0]) == 0


def test_an_unfinished_visit_is_not_counted(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 2), state=VisitState.ASSIGNED)

    shape = visit_lengths.visit_lengths(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert shape.visits == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_lengths.visit_lengths(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-lengths", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["band"] for row in rows] == [
        "under 30",
        "30 to 44",
        "45 to 59",
        "60 to 89",
        "90 and over",
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-lengths", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "band,visits,minutes,share_bp"
    assert len(out.splitlines()) == 6
