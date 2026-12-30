"""What each kind of care cost in pay.

The minutes are the care that reached a client and the pay is those minutes at the rate of the
carer who delivered them, which is the figure the pay run is built from.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import task_cost
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window, a_visit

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


def test_each_kind_of_care_is_priced_at_the_carers_rate(database: Database, seeded: None) -> None:
    a_task_visit(database, task="personal_care", minutes=300, day_on=date(2026, 3, 3))

    report = task_cost.task_costs(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].task == "personal_care"
    assert report.rows[0].delivered_minutes == 300
    assert report.rows[0].pay_cents == 7_500
    assert report.rows[0].cost_per_hour_cents == 1_500
    assert report.cost_per_hour_cents == 1_500


def test_the_kinds_of_care_are_added_up_apart(database: Database, seeded: None) -> None:
    a_task_visit(database, task="personal_care", minutes=300, day_on=date(2026, 3, 3))
    a_task_visit(database, task="medication_round", minutes=120, day_on=date(2026, 3, 4))

    report = task_cost.task_costs(database, **WINDOW)

    assert [row.task for row in report.rows] == ["personal_care", "medication_round"]
    assert report.delivered_minutes == 420
    assert report.pay_cents == 10_500


def test_a_visit_that_was_called_off_costs_nothing(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), state=VisitState.CANCELLED)

    assert task_cost.task_costs(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        task_cost.task_costs(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "task-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "task-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("task,visits,delivered_minutes,pay_cents,cost_per_hour_cents")
