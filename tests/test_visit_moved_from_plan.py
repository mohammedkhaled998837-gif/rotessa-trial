"""Visits that no longer match the plan line they came from."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_moved_from_plan
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_plan_line(database: Database) -> None:
    """An active plan with one line: Mondays at nine for an hour."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="cp_1",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=date(2025, 12, 1),
            ends_on=None,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id="pv_1",
            care_plan_id="cp_1",
            weekday=0,
            window_start_minute=9 * 60,
            window_end_minute=10 * 60,
            duration_minutes=60,
            required_skill=None,
            task="personal care",
        ),
    )


def a_visit(database: Database, *, start_minute: int = 9 * 60, minutes: int = 60) -> None:
    """The visit the rota made from that line, moved or not."""
    visit_store.insert(
        database,
        Visit(
            id="vis_1",
            client_id=CLIENT_ID,
            plan_visit_id="pv_1",
            carer_id=None,
            visit_date=date(2026, 1, 5),
            window_start_minute=start_minute,
            window_end_minute=start_minute + minutes,
            duration_minutes=minutes,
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


def test_a_visit_moved_later_is_listed(database: Database, seeded: None) -> None:
    a_plan_line(database)
    a_visit(database, start_minute=11 * 60)

    report = visit_moved_from_plan.visit_moved_from_plan(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_1"]
    assert report.rows[0].planned_start == 9 * 60
    assert report.rows[0].start_minute == 11 * 60


def test_a_visit_that_still_matches_is_left_out(database: Database, seeded: None) -> None:
    a_plan_line(database)
    a_visit(database)

    assert visit_moved_from_plan.visit_moved_from_plan(database, **WINDOW).rows == ()


def test_a_shorter_visit_is_listed(database: Database, seeded: None) -> None:
    a_plan_line(database)
    a_visit(database, minutes=45)

    report = visit_moved_from_plan.visit_moved_from_plan(database, **WINDOW)

    assert report.visits == 1
    assert report.minutes_moved == -15


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_moved_from_plan.visit_moved_from_plan(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "visit-moved-from-plan", "--from", "2026-01-01", "--to", "2026-01-31"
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
        "visit-moved-from-plan",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,visit_date,start,end,minutes,planned_start,planned_end,planned_minutes"
    )
