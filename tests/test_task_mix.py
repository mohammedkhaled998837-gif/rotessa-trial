"""What the delivered care consisted of: the tasks, and the share each took.

A mix is only honest if it counts what was delivered rather than what was planned, so
the tests pin the completed visits, the tasks with different lengths, and the shares
that add up to the window's minutes.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import task_mix
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def a_visit_for(
    database: Database,
    *,
    day_on: date,
    task: str,
    minutes: int = 60,
    state: VisitState = VisitState.COMPLETED,
) -> Visit:
    """A visit of a known task and length."""
    visit = Visit(
        id=f"vis_task_{day_on.isoformat()}_{minutes}_{task[:8]}",
        client_id=CLIENT_ID,
        plan_visit_id=None,
        carer_id=None,
        visit_date=day_on,
        window_start_minute=9 * 60,
        window_end_minute=10 * 60,
        duration_minutes=minutes,
        task=task,
        required_skill=None,
        state=state,
        started_at=CLOCK.now() if state is VisitState.COMPLETED else None,
        completed_at=CLOCK.now() if state is VisitState.COMPLETED else None,
        minutes_delivered=minutes if state is VisitState.COMPLETED else None,
        outcome_note=None,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )
    visit_store.insert(database, visit)
    return visit


def test_the_mix_splits_the_minutes_by_the_task(database: Database, seeded: None) -> None:
    a_visit_for(database, day_on=date(2026, 3, 2), task="personal care", minutes=90)
    a_visit_for(database, day_on=date(2026, 3, 3), task="medication", minutes=30)

    mix = task_mix.task_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.minutes == 120
    assert mix.visits == 2
    assert [(task.task, task.minutes, task.share_bp) for task in mix.tasks] == [
        ("personal_care", 90, 7_500),
        ("medication", 30, 2_500),
    ]


def test_a_visit_that_did_not_happen_delivered_no_care(database: Database, seeded: None) -> None:
    a_visit_for(database, day_on=date(2026, 3, 2), task="personal care", minutes=60)
    a_visit_for(
        database,
        day_on=date(2026, 3, 3),
        task="personal care",
        minutes=60,
        state=VisitState.MISSED,
    )

    mix = task_mix.task_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.visits == 1
    assert mix.minutes == 60


def test_a_visit_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_visit_for(database, day_on=date(2026, 4, 6), task="personal care")

    mix = task_mix.task_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert mix.tasks == ()
    assert mix.minutes == 0


def test_a_task_with_nothing_written_against_it_still_counts(
    database: Database, seeded: None
) -> None:
    a_visit_for(database, day_on=date(2026, 3, 2), task="   ")

    mix = task_mix.task_mix(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [task.task for task in mix.tasks] == ["unspecified"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        task_mix.task_mix(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    payload = json_ok(capsys, "report", "task-mix", "--from", "2026-03-01", "--to", "2026-03-31")

    assert payload["visits"] == 1
    assert payload["tasks"][0]["task"] == "personal_care"
    assert payload["tasks"][0]["share_bp"] == 10_000


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)

    status, out, _ = run(
        capsys, "report", "task-mix", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "task,visits,minutes,share_percent"
    assert out.splitlines()[1].startswith("personal_care,1,")
