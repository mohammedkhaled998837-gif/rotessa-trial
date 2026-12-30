"""Visit notes: what was seen, written once, and only after the visit started."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import notes as note_service
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 11, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_note_is_recorded_on_a_completed_visit(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    note = note_service.add(
        desk, CLOCK, visit_id=visit.id, text="  had not eaten since yesterday  ", actor="carer"
    )

    assert note.note == "had not eaten since yesterday"
    assert note.recorded_by == "carer"


def test_a_note_cannot_be_written_before_the_visit_starts(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    with pytest.raises(RuleError) as caught:
        note_service.add(desk, CLOCK, visit_id=visit.id, text="all fine", actor="carer")

    assert "has not started" in str(caught.value)


def test_an_empty_note_is_refused(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    with pytest.raises(InputError) as caught:
        note_service.add(desk, CLOCK, visit_id=visit.id, text="   ", actor="carer")

    assert "needs something written" in str(caught.value)


def test_a_note_longer_than_the_limit_is_refused(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    with pytest.raises(InputError) as caught:
        note_service.add(desk, CLOCK, visit_id=visit.id, text="x" * 2_001, actor="carer")

    assert "longer than" in str(caught.value)


def test_a_correction_is_a_second_note_not_an_edit(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)

    note_service.add(desk, CLOCK, visit_id=visit.id, text="left at 10:05", actor="carer")
    note_service.add(
        desk, CLOCK, visit_id=visit.id, text="left at 10:20, clock was wrong", actor="manager"
    )

    notes = note_service.for_visit(desk, visit.id)

    assert [note.note for note in notes] == [
        "left at 10:05",
        "left at 10:20, clock was wrong",
    ]


def test_a_missed_visit_takes_a_note_too(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)

    note = note_service.add(
        desk, CLOCK, visit_id=visit.id, text="nobody answered the door", actor="carer"
    )

    assert note.visit_id == visit.id
