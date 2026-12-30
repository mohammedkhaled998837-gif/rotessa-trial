"""Visits booked on a day the carer never works."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carers as carer_rules
from rotessa.domain import visit_on_carer_pattern
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_pattern_day(database: Database, *, weekday: int) -> None:
    """A weekday the seeded carer never works."""
    carer_rules.add_pattern(
        database, CLOCK, carer_id=CARER_ID, weekday=weekday, note="school run", actor="manager"
    )


def a_visit(database: Database, *, visit_id: str, visit_date: date) -> None:
    """One visit with the seeded carer on it."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=visit_date,
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.ASSIGNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_visit_on_a_never_work_day_is_listed(database: Database, seeded: None) -> None:
    a_pattern_day(database, weekday=2)  # Wednesday
    a_visit(database, visit_id="vis_1", visit_date=date(2026, 1, 7))

    report = visit_on_carer_pattern.visit_on_carer_pattern(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_1"]
    assert report.rows[0].weekday == "Wednesday"
    assert report.rows[0].note == "school run"


def test_a_visit_on_another_day_is_left_out(database: Database, seeded: None) -> None:
    a_pattern_day(database, weekday=2)
    a_visit(database, visit_id="vis_2", visit_date=date(2026, 1, 8))

    assert visit_on_carer_pattern.visit_on_carer_pattern(database, **WINDOW).rows == ()


def test_an_unassigned_visit_is_not_read(database: Database, seeded: None) -> None:
    a_pattern_day(database, weekday=2)
    visit_store.insert(
        database,
        Visit(
            id="vis_3",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=date(2026, 1, 7),
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.PLANNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )

    assert visit_on_carer_pattern.visit_on_carer_pattern(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_on_carer_pattern.visit_on_carer_pattern(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "visit-on-carer-pattern", "--from", "2026-01-01", "--to", "2026-01-31"
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "visit-on-carer-pattern",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,carer_reference,client_reference,visit_date,weekday,note"
    )
