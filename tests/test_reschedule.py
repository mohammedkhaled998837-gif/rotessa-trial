"""Moving a visit and cancelling one with notice."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reschedule
from rotessa.domain import visits as visit_service
from rotessa.errors import ConflictError, InputError, RuleError, TransitionError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_a_visit_moves_to_a_new_window(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    moved = reschedule.move(
        database,
        CLOCK,
        visit_id=visit.id,
        window_start=600,
        window_end=660,
        actor="coordinator",
    )
    assert moved.window_start_minute == 600
    assert moved.window == "10:00-11:00"


def test_a_move_that_clashes_with_travel_is_refused(database: Database, seeded: None) -> None:
    first = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    visit_store.update(database, first.id, {"window_start_minute": 600, "window_end_minute": 660})
    second = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED, minutes=45)
    with pytest.raises(ConflictError) as caught:
        reschedule.move(
            database,
            CLOCK,
            visit_id=second.id,
            window_start=660,
            window_end=720,
            actor="coordinator",
        )
    assert "clash" in caught.value.message


def test_a_started_visit_cannot_move(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.IN_PROGRESS)
    with pytest.raises(RuleError):
        reschedule.move(
            database,
            CLOCK,
            visit_id=visit.id,
            window_start=600,
            window_end=660,
            actor="coordinator",
        )


def test_a_duration_that_does_not_fit_is_refused(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    with pytest.raises(InputError):
        reschedule.move(
            database,
            CLOCK,
            visit_id=visit.id,
            window_start=600,
            window_end=610,
            duration_minutes=30,
            actor="coordinator",
        )


def test_a_late_cancellation_is_refused_without_force(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    with pytest.raises(RuleError) as caught:
        visit_service.cancel(
            database,
            CLOCK,
            visit_id=visit.id,
            actor="coordinator",
            reason="client in hospital",
        )
    assert "notice" in caught.value.message


def test_a_late_cancellation_is_allowed_when_forced(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    cancelled = visit_service.cancel(
        database,
        CLOCK,
        visit_id=visit.id,
        actor="coordinator",
        reason="client in hospital",
        force=True,
    )
    assert cancelled.state is VisitState.CANCELLED
    assert cancelled.outcome_note == "client in hospital"


def test_a_cancellation_with_notice_is_allowed(database: Database, seeded: None) -> None:
    later = MONDAY + timedelta(days=7)
    visit = a_visit(database, CLOCK.now(), day_on=later, state=VisitState.ASSIGNED)
    cancelled = visit_service.cancel(
        database,
        CLOCK,
        visit_id=visit.id,
        actor="coordinator",
        reason="planned hospital stay",
    )
    assert cancelled.state is VisitState.CANCELLED


def test_cancelling_a_completed_visit_is_refused(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    with pytest.raises(TransitionError) as caught:
        visit_service.cancel(
            database,
            CLOCK,
            visit_id=visit.id,
            actor="coordinator",
            reason="wrong",
            force=True,
        )
    assert "cannot move" in str(caught.value)


def test_a_move_onto_a_day_the_carer_is_on_leave_is_refused(
    database: Database, seeded: None
) -> None:
    """The assignment path refuses an absent carer, so a move must refuse it too."""
    from rotessa.domain import carers as carer_service

    carer_service.add_leave(
        database,
        CLOCK,
        carer_id="car_1",
        starts_on=MONDAY,
        ends_on=MONDAY,
        reason="annual leave",
        actor="coordinator",
    )
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    with pytest.raises(ConflictError) as caught:
        reschedule.move(
            database,
            CLOCK,
            visit_id=visit.id,
            window_start=600,
            window_end=660,
            actor="coordinator",
        )
    assert "unavailable" in caught.value.message
    assert "annual leave" in (caught.value.hint or "")


def test_a_move_that_would_pass_the_contracted_hours_is_refused(
    database: Database, seeded: None
) -> None:
    """Lengthening a visit is measured against the week, as assignment measures it."""
    from rotessa.store import carers as carer_store

    carer_store.update(database, "car_1", {"contracted_minutes_per_week": 60})
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED, minutes=60)
    with pytest.raises(RuleError) as caught:
        reschedule.move(
            database,
            CLOCK,
            visit_id=visit.id,
            window_start=540,
            window_end=660,
            actor="coordinator",
            duration_minutes=90,
        )
    assert "contracted hours" in caught.value.message


def test_a_move_that_keeps_the_week_inside_the_contract_still_works(
    database: Database, seeded: None
) -> None:
    """The new check measures the difference, not the visit twice."""
    from rotessa.store import carers as carer_store

    carer_store.update(database, "car_1", {"contracted_minutes_per_week": 120})
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED, minutes=60)
    moved = reschedule.move(
        database,
        CLOCK,
        visit_id=visit.id,
        window_start=540,
        window_end=660,
        actor="coordinator",
        duration_minutes=90,
    )
    assert moved.duration_minutes == 90
