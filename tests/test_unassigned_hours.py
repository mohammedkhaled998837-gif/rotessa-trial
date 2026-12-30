"""How many rota hours each month had nobody booked for them.

A visit counts when it is still planned and nobody is booked on it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import unassigned_hours
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_visit(
    database: Database,
    *,
    suffix: str,
    on: date,
    minutes: int = 60,
    carer: str | None = None,
) -> None:
    """One planned visit, with a carer booked or not."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{suffix}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=carer,
            visit_date=on,
            window_start_minute=540,
            window_end_minute=540 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.PLANNED,
            started_at=None,
            completed_at=None,
            minutes_delivered=None,
            outcome_note=None,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_hours_are_the_unassigned_visits_own_minutes(database: Database, seeded: None) -> None:
    a_visit(database, suffix="a", on=date(2026, 1, 5), minutes=120)
    a_visit(database, suffix="b", on=date(2026, 1, 6), minutes=60)
    a_visit(database, suffix="c", on=date(2026, 1, 7), minutes=60, carer="car_1")

    report = unassigned_hours.unassigned_hours(database, **WINDOW)

    january = report.months[0]
    assert january.unassigned == 2
    assert january.minutes == 180
    assert january.hours == 3.0
    assert january.share == pytest.approx(2 / 3)
    assert january.clients == 1


def test_a_month_with_nothing_due_has_no_share(database: Database, seeded: None) -> None:
    a_visit(database, suffix="d", on=date(2026, 1, 5))

    report = unassigned_hours.unassigned_hours(database, **WINDOW)

    assert report.months[1].share is None
    assert report.minutes == 60


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        unassigned_hours.unassigned_hours(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "unassigned-hours", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "unassigned-hours", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,unassigned,minutes,hours,clients,visits,share"
