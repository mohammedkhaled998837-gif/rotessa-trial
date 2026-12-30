"""What the planned care is worth a week, by kind.

The value is the plan as written at the rate the client's contract pays, so it is the week the
agency has agreed to deliver rather than the week it delivered.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_task_value
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def a_plan(database: Database, *, lines: list[tuple[str, int]]) -> None:
    """One active plan with a line per kind of care."""
    now = CLOCK.now()
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_1",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=date(2026, 1, 5),
            ends_on=None,
            review_due_on=None,
            created_at=now,
            created_by="manager",
        ),
    )
    for position, (task, minutes) in enumerate(lines, start=1):
        plan_store.insert_plan_visit(
            database,
            PlanVisit(
                id=f"pv_{position}",
                care_plan_id="plan_1",
                weekday=position - 1,
                window_start_minute=9 * 60,
                window_end_minute=9 * 60 + minutes,
                duration_minutes=minutes,
                required_skill=None,
                task=task,
            ),
        )


def test_each_kind_of_planned_care_is_priced(database: Database, seeded: None) -> None:
    a_plan(database, lines=[("personal_care", 600)])

    report = plan_task_value.plan_task_value(database, as_of=AS_OF)

    assert report.rows[0].task == "personal_care"
    assert report.rows[0].weekly_minutes == 600
    assert report.rows[0].weekly_value_cents == 24_000
    assert report.rows[0].value_per_hour_cents == 2_400


def test_the_kinds_of_care_are_added_up_apart(database: Database, seeded: None) -> None:
    a_plan(database, lines=[("personal_care", 600), ("medication_round", 120)])

    report = plan_task_value.plan_task_value(database, as_of=AS_OF)

    assert [row.task for row in report.rows] == ["personal_care", "medication_round"]
    assert report.weekly_minutes == 720
    assert report.weekly_value_cents == 28_800


def test_a_client_with_no_plan_is_not_in_the_book(database: Database, seeded: None) -> None:
    assert plan_task_value.plan_task_value(database, as_of=AS_OF).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-task-value", "--as-of", "2026-03-31")

    assert [row["task"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-task-value", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "task,clients,weekly_minutes,weekly_value_cents,value_per_hour_cents"
    )
