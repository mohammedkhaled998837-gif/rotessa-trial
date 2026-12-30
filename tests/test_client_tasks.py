"""What each client's care actually consisted of.

The tasks are read from the delivered visits in the long shape, so an agency's own kinds of
care need no new column, and the longest task reads first within a client.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_tasks
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_visit_of(database: Database, *, task: str, minutes: int, day_on: date) -> None:
    """A completed visit of a kind of care."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{task}_{day_on.isoformat()}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=day_on,
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task=task,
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


def test_each_kind_of_care_gets_its_row(database: Database, seeded: None) -> None:
    a_visit_of(database, task="personal care", minutes=60, day_on=date(2026, 3, 2))
    a_visit_of(database, task="company", minutes=30, day_on=date(2026, 3, 3))

    report = client_tasks.client_tasks(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [(row.task, row.visits, row.minutes) for row in report.rows] == [
        ("personal_care", 1, 60),
        ("company", 1, 30),
    ]
    assert report.clients == 1


def test_the_longest_task_reads_first_within_a_client(database: Database, seeded: None) -> None:
    a_visit_of(database, task="company", minutes=30, day_on=date(2026, 3, 2))
    a_visit_of(database, task="personal care", minutes=120, day_on=date(2026, 3, 3))

    report = client_tasks.client_tasks(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.rows[0].task == "personal_care"


def test_a_visit_with_no_task_is_named(database: Database, seeded: None) -> None:
    a_visit_of(database, task="", minutes=30, day_on=date(2026, 3, 2))

    report = client_tasks.client_tasks(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.rows[0].task == client_tasks.NO_TASK


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_tasks.client_tasks(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-tasks", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-tasks", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,task,visits,minutes"]
