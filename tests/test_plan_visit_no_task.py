"""Active plan lines that say nothing about what the visit is for."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_visit_no_task
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan_with(database: Database, *, task: str, state: PlanState = PlanState.ACTIVE) -> None:
    """One plan with a single morning visit, and whatever the visit is for."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="cp_1",
            client_id=CLIENT_ID,
            version=2,
            state=state,
            starts_on=date(2026, 1, 1),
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
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=45,
            required_skill=None,
            task=task,
        ),
    )


def test_a_line_with_no_task_is_listed(database: Database, seeded: None) -> None:
    a_plan_with(database, task="  ")

    report = plan_visit_no_task.plan_visit_no_task(database)

    assert [row.client_reference for row in report.rows] == ["CLI-0001"]
    assert report.rows[0].weekday == "Monday"
    assert report.rows[0].minutes == 45
    assert report.lines == 1


def test_a_line_with_a_task_is_left_out(database: Database, seeded: None) -> None:
    a_plan_with(database, task="personal care")

    assert plan_visit_no_task.plan_visit_no_task(database).rows == ()


def test_a_superseded_plan_is_not_read(database: Database, seeded: None) -> None:
    a_plan_with(database, task="", state=PlanState.SUPERSEDED)

    report = plan_visit_no_task.plan_visit_no_task(database)

    assert report.rows == ()
    assert report.active_lines == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "plan-visit-no-task"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-visit-no-task", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "client_reference,plan_version,weekday,start,minutes"
