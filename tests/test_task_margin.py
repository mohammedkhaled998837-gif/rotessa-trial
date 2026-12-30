"""What each kind of care earns over what it costs in pay.

The value is the delivered minutes at the client's contract rate and the cost is the same minutes at
the carer's rate, so the two sides are the same care read twice.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import task_margin
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_task_visit(database: Database, *, task: str, minutes: int, day_on: date) -> None:
    """One completed visit of a kind of care."""
    now = CLOCK.now()
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{task.replace(' ', '_')}_{day_on.isoformat()}",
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
            started_at=now,
            completed_at=now,
            minutes_delivered=minutes,
            outcome_note="",
            created_at=now,
            updated_at=now,
        ),
    )


def test_a_kind_of_care_earns_over_its_pay(database: Database, seeded: None) -> None:
    a_task_visit(database, task="personal_care", minutes=600, day_on=date(2026, 3, 3))

    report = task_margin.task_margins(database, **WINDOW)

    row = report.rows[0]
    assert row.billed_cents == 24_000
    assert row.pay_cents == 15_000
    assert row.margin_cents == 9_000
    assert row.margin_per_hour_cents == 900
    assert report.margin_cents == 9_000


def test_the_kinds_of_care_are_read_apart(database: Database, seeded: None) -> None:
    a_task_visit(database, task="personal_care", minutes=600, day_on=date(2026, 3, 3))
    a_task_visit(database, task="medication_round", minutes=120, day_on=date(2026, 3, 4))

    report = task_margin.task_margins(database, **WINDOW)

    assert [row.task for row in report.rows] == ["medication_round", "personal_care"]
    assert report.margin_cents == 10_800


def test_a_visit_with_no_delivered_care_is_left_out(database: Database, seeded: None) -> None:
    a_task_visit(database, task="personal_care", minutes=600, day_on=date(2026, 3, 3))

    report = task_margin.task_margins(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert report.rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        task_margin.task_margins(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "task-margin", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "task-margin", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "task,delivered_minutes,billed_cents,pay_cents,margin_cents,margin_per_hour_cents"
    )
