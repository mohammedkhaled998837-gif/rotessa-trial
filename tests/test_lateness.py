"""Visits that started after their window: counted, ranked, and not confused
with a missed visit.

The distinction is the point of the report. A late visit happened, so it is a
scheduling question; a missed visit did not, so it is a care question.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reports
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def start_at(database: Database, visit_id: str, *, hour: int, minute: int) -> None:
    """Record the moment a visit started, as the visit service would."""
    moment = datetime(2026, 3, 16, hour, minute, tzinfo=timezone.utc)
    visit_store.update(
        database,
        visit_id,
        {"started_at": store_instant(moment), "updated_at": store_instant(moment)},
    )


def test_a_visit_started_after_its_window_is_reported(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    start_at(desk, visit.id, hour=10, minute=25)

    rows = reports.lateness(desk, start=MONDAY, end=MONDAY)

    assert len(rows) == 1
    assert rows[0].late_minutes == 25
    assert rows[0].window == "09:00-10:00"
    assert rows[0].carer_reference == "CAR-001"


def test_a_visit_started_inside_its_window_is_not_reported(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    start_at(desk, visit.id, hour=9, minute=30)

    assert reports.lateness(desk, start=MONDAY, end=MONDAY) == []


def test_a_visit_that_never_started_is_not_late(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    assert reports.lateness(desk, start=MONDAY, end=MONDAY) == []


def test_the_worst_late_start_comes_first(desk: Database) -> None:
    first = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    start_at(desk, first.id, hour=10, minute=5)
    second = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED, minutes=90)
    start_at(desk, second.id, hour=11, minute=0)

    rows = reports.lateness(desk, start=MONDAY, end=MONDAY)

    assert [row.late_minutes for row in rows] == [60, 5]


def test_a_window_that_runs_backwards_is_refused(desk: Database) -> None:
    from rotessa.errors import InputError

    with pytest.raises(InputError):
        reports.lateness(desk, start=MONDAY, end=date(2026, 3, 1))
