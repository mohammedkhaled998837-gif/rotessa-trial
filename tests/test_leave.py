"""Recording leave must not leave visits with an absent carer."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carers
from rotessa.domain.carers import LeaveResult
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def take_leave(
    database: Database,
    *,
    starts_on: date,
    ends_on: date,
    reason: str = "annual leave",
    release_visits: bool = False,
) -> LeaveResult:
    """Record leave through the service, with the arguments a test cares about."""
    return carers.add_leave(
        database,
        CLOCK,
        carer_id="car_1",
        starts_on=starts_on,
        ends_on=ends_on,
        reason=reason,
        actor="coordinator",
        release_visits=release_visits,
    )


def test_leave_is_refused_while_visits_are_assigned(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    with pytest.raises(RuleError) as caught:
        take_leave(database, starts_on=MONDAY, ends_on=MONDAY)
    assert "already has 1 visit(s) in the period" in caught.value.message
    assert "--release" in (caught.value.hint or "")


def test_leave_releases_the_visits_when_asked(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    result = take_leave(database, starts_on=MONDAY, ends_on=MONDAY, release_visits=True)
    assert result.affected == 1
    released = visit_store.get(database, visit.id)
    assert released.state is VisitState.PLANNED
    assert released.carer_id is None


def test_leave_with_no_visits_needs_no_release(database: Database, seeded: None) -> None:
    result = take_leave(
        database,
        starts_on=MONDAY + timedelta(days=3),
        ends_on=MONDAY + timedelta(days=5),
        reason="training",
    )
    assert result.affected == 0


def test_leave_refuses_a_backwards_range(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        take_leave(
            database,
            starts_on=MONDAY + timedelta(days=5),
            ends_on=MONDAY,
            reason="mistake",
        )


def test_leave_needs_a_reason(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        take_leave(database, starts_on=MONDAY, ends_on=MONDAY, reason="   ")


def test_completed_visits_are_not_released_by_leave(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    result = take_leave(
        database, starts_on=MONDAY, ends_on=MONDAY, reason="sick", release_visits=True
    )
    assert result.affected == 0
    assert visit_store.get(database, visit.id).state is VisitState.COMPLETED
