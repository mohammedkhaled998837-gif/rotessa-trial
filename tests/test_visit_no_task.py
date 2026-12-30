"""Visits on the rota that say nothing about what the carer is there to do."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visit_no_task
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def a_visit(
    database: Database, *, visit_id: str, task: str, state: VisitState = VisitState.ASSIGNED
) -> None:
    """One rostered visit, with or without a task on it."""
    visit_store.insert(
        database,
        Visit(
            id=visit_id,
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=None,
            visit_date=date(2026, 1, 7),
            window_start_minute=8 * 60,
            window_end_minute=9 * 60,
            duration_minutes=60,
            task=task,
            required_skill=None,
            state=state,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_a_visit_with_no_task_is_listed(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_1", task="")

    report = visit_no_task.visit_no_task(database, **WINDOW)

    assert [row.visit_id for row in report.rows] == ["vis_1"]
    assert report.rows[0].minutes == 60
    assert report.rostered == 1


def test_a_visit_with_a_task_is_left_out(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_2", task="personal care")

    report = visit_no_task.visit_no_task(database, **WINDOW)

    assert report.rows == ()
    assert report.rostered == 1


def test_a_cancelled_visit_is_not_counted(database: Database, seeded: None) -> None:
    a_visit(database, visit_id="vis_3", task="", state=VisitState.CANCELLED)

    report = visit_no_task.visit_no_task(database, **WINDOW)

    assert report.rows == ()
    assert report.rostered == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        visit_no_task.visit_no_task(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "visit-no-task", "--from", "2026-01-01", "--to", "2026-01-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "visit-no-task", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "visit_id,client_reference,visit_date,state,minutes"
