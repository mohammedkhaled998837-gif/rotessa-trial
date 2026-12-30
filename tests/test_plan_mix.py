"""What the active plans ask for, by the kind of care.

The week is counted from the plan lines, so two visits on a Monday contribute both, and a
client with no active plan contributes nothing.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import plan_mix
from rotessa.specs.enums import PlanState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_plan(database: Database, *, lines: list[tuple[str, int, int]]) -> None:
    """An active plan with a line for each (task, weekday, minutes)."""
    plan_store.insert_plan(
        database,
        CarePlan(
            id="plan_1",
            client_id=CLIENT_ID,
            version=1,
            state=PlanState.ACTIVE,
            starts_on=date(2026, 3, 2),
            ends_on=None,
            review_due_on=None,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )
    for index, (task, weekday, minutes) in enumerate(lines):
        plan_store.insert_plan_visit(
            database,
            PlanVisit(
                id=f"plv_{index}",
                care_plan_id="plan_1",
                weekday=weekday,
                window_start_minute=9 * 60,
                window_end_minute=9 * 60 + minutes,
                duration_minutes=minutes,
                required_skill=None,
                task=task,
            ),
        )


def test_the_week_is_added_up_by_kind_of_care(database: Database, seeded: None) -> None:
    a_plan(
        database,
        lines=[("personal care", 0, 60), ("personal care", 2, 60), ("medication", 1, 15)],
    )

    mix = plan_mix.plan_mix(database)

    assert [(row.task, row.visits_a_week, row.minutes_a_week) for row in mix.tasks] == [
        ("personal_care", 2, 120),
        ("medication", 1, 15),
    ]
    assert mix.visits_a_week == 3


def test_the_largest_task_reads_first(database: Database, seeded: None) -> None:
    a_plan(database, lines=[("medication", 0, 30), ("personal care", 1, 120)])

    mix = plan_mix.plan_mix(database)

    assert mix.tasks[0].task == "personal_care"


def test_a_line_with_no_task_is_named(database: Database, seeded: None) -> None:
    a_plan(database, lines=[("", 0, 60)])

    mix = plan_mix.plan_mix(database)

    assert mix.tasks[0].task == plan_mix.NO_TASK


def test_a_client_with_no_plan_contributes_nothing(database: Database, seeded: None) -> None:
    mix = plan_mix.plan_mix(database)

    assert mix.tasks == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "plan-mix")

    assert [(row["task"], row["visits_a_week"]) for row in rows] == [("personal_care", 1)]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "plan-mix", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "task,clients,visits_a_week,minutes_a_week"
    assert out.splitlines()[1] == "personal_care,1,1,60"
