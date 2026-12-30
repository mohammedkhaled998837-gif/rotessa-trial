"""Completed visits with no note: the half of the record that is missing.

The report is about the record, not the carer: the visit says the care happened,
and the note is what an inspection reads to know what it was like.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import notes as note_service
from rotessa.domain import reports
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_completed_visit_without_a_note_is_listed(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    rows = reports.without_notes(desk, start=MONDAY, end=MONDAY)

    assert [row.visit_id for row in rows] == [visit.id]
    assert rows[0].window == "09:00-10:00"
    assert rows[0].minutes_delivered == 60


def test_a_note_takes_the_visit_off_the_list(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    note_service.add(desk, CLOCK, visit_id=visit.id, text="ate a full breakfast", actor="carer")

    assert reports.without_notes(desk, start=MONDAY, end=MONDAY) == []


def test_a_missed_visit_is_not_on_this_list(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    assert reports.without_notes(desk, start=MONDAY, end=MONDAY) == []


def test_the_list_is_oldest_first(desk: Database) -> None:
    later = a_visit(desk, CLOCK.now(), day_on=MONDAY.replace(day=17), state=VisitState.COMPLETED)
    earlier = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    rows = reports.without_notes(desk, start=MONDAY, end=MONDAY.replace(day=18))

    assert [row.visit_id for row in rows] == [earlier.id, later.id]
