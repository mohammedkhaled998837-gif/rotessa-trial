"""Agreed care that never reached the rota."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_line_never_rostered
from rotessa.errors import InputError
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
#: Four Mondays: 5, 12, 19 and 26 January 2026.
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_plan_line(database: Database, *, weekday: int = 0, task: str = "personal care") -> None:
    """One active plan with a single standing visit on a weekday."""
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
            weekday=weekday,
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=60,
            required_skill=None,
            task=task,
        ),
    )


def a_visit_from_the_line(database: Database, *, visit_date: date) -> None:
    """The visit the rota generated from that line."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{visit_date.isoformat()}",
            client_id=CLIENT_ID,
            plan_visit_id="pv_1",
            carer_id=None,
            visit_date=visit_date,
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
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


def test_a_line_with_no_visits_is_listed(database: Database, seeded: None) -> None:
    a_plan_line(database)

    report = plan_line_never_rostered.plan_line_never_rostered(database, **WINDOW)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].weekday == "Monday"
    assert report.rows[0].weeks == 4
    assert report.minutes == 240


def test_a_line_with_a_visit_is_left_out(database: Database, seeded: None) -> None:
    a_plan_line(database)
    a_visit_from_the_line(database, visit_date=date(2026, 1, 5))

    assert plan_line_never_rostered.plan_line_never_rostered(database, **WINDOW).rows == ()


def test_a_window_without_the_weekday_is_not_read(database: Database, seeded: None) -> None:
    a_plan_line(database, weekday=6)

    report = plan_line_never_rostered.plan_line_never_rostered(
        database, start=date(2026, 1, 5), end=date(2026, 1, 9)
    )

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        plan_line_never_rostered.plan_line_never_rostered(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "plan-line-never-rostered",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    # The seeded desk has a plan line of its own, so the shape is what is asserted here.
    assert all(
        set(row)
        == {
            "client_reference",
            "plan_version",
            "weekday",
            "start_minute",
            "minutes",
            "task",
            "weeks",
        }
        for row in rows
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "plan-line-never-rostered",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("client_reference,plan_version,weekday,start,minutes,task,weeks")
