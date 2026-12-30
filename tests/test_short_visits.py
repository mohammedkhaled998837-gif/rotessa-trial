"""A visit that delivered materially less than it was booked for.

The rule has to separate rounding from a gap, so the boundary is tested from
both sides: five minutes short closes quietly, twenty of sixty does not.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visits as visit_service
from rotessa.errors import RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def a_started_visit(desk: Database):
    return a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.IN_PROGRESS)


def test_a_short_visit_needs_a_reason(desk: Database) -> None:
    visit = a_started_visit(desk)

    with pytest.raises(RuleError) as caught:
        visit_service.complete(desk, CLOCK, visit_id=visit.id, minutes_delivered=20, actor="carer")

    assert "20 of 60 booked minutes" in str(caught.value)


def test_the_same_visit_closes_with_a_note(desk: Database) -> None:
    visit = a_started_visit(desk)

    closed = visit_service.complete(
        desk,
        CLOCK,
        visit_id=visit.id,
        minutes_delivered=20,
        note="client asked to stop after breakfast",
        actor="carer",
    )

    assert closed.minutes_delivered == 20
    assert closed.outcome_note == "client asked to stop after breakfast"


def test_five_minutes_short_is_rounding_not_a_gap(desk: Database) -> None:
    visit = a_started_visit(desk)

    closed = visit_service.complete(
        desk, CLOCK, visit_id=visit.id, minutes_delivered=55, actor="carer"
    )

    assert closed.minutes_delivered == 55


def test_sixteen_minutes_short_of_an_hour_is_material(desk: Database) -> None:
    visit = a_started_visit(desk)

    with pytest.raises(RuleError):
        visit_service.complete(desk, CLOCK, visit_id=visit.id, minutes_delivered=44, actor="carer")


def test_the_override_closes_it_without_a_sentence(desk: Database) -> None:
    visit = a_started_visit(desk)

    closed = visit_service.complete(
        desk, CLOCK, visit_id=visit.id, minutes_delivered=20, allow_short=True, actor="manager"
    )

    assert closed.minutes_delivered == 20


def test_more_than_booked_needs_no_ceremony(desk: Database) -> None:
    visit = a_started_visit(desk)

    closed = visit_service.complete(
        desk, CLOCK, visit_id=visit.id, minutes_delivered=90, actor="carer"
    )

    assert closed.minutes_delivered == 90
