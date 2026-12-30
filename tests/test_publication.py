"""Publishing a rota week: what it freezes and what it lets through.

A published week is a promise to a carer and a client. The tool cannot un-tell
either of them, so the tests here care about the refusal, about the deliberate
override, and about the fact that a move inside a draft week stays cheap.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import publication, reschedule
from rotessa.domain import visits as visit_service
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)
WEDNESDAY = date(2026, 3, 18)
TUESDAY = date(2026, 3, 17)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_week_is_published_once_it_has_visits(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)

    publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager", note="week 12")

    assert publication.published(desk, WEDNESDAY) is not None


def test_a_week_with_nothing_in_it_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    assert "nothing to publish" in str(caught.value)


def test_a_week_that_does_not_start_on_monday_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        publication.publish(desk, CLOCK, week_start=TUESDAY, actor="manager")

    assert "starts on a Monday" in str(caught.value)


def test_the_same_week_cannot_be_published_twice(desk: Database) -> None:
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    with pytest.raises(DuplicateError) as caught:
        publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    assert "already published" in str(caught.value)


def test_moving_a_visit_in_a_published_week_is_refused(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    with pytest.raises(RuleError) as caught:
        reschedule.move(
            desk,
            CLOCK,
            visit_id=visit.id,
            window_start=11 * 60,
            window_end=12 * 60,
            actor="manager",
        )

    assert "was published" in str(caught.value)


def test_the_same_move_goes_through_once_the_carer_was_told(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    moved = reschedule.move(
        desk,
        CLOCK,
        visit_id=visit.id,
        window_start=11 * 60,
        window_end=12 * 60,
        actor="manager",
        after_publish=True,
    )

    assert moved.window_start_minute == 11 * 60


def test_a_move_in_a_draft_week_needs_no_such_thing(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)

    moved = reschedule.move(
        desk,
        CLOCK,
        visit_id=visit.id,
        window_start=11 * 60,
        window_end=12 * 60,
        actor="manager",
    )

    assert moved.window_start_minute == 11 * 60


def test_cancelling_in_a_published_week_is_refused_too(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    publication.publish(desk, CLOCK, week_start=MONDAY, actor="manager")

    with pytest.raises(RuleError) as caught:
        visit_service.cancel(
            desk, CLOCK, visit_id=visit.id, reason="client in hospital", actor="manager"
        )

    assert "was published" in str(caught.value)
