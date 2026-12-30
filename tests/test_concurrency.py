"""Two coordinators, one visit: the second write is refused, not applied.

The tool has no sessions, so a stale write is what happens when one person holds
a row they read before somebody else changed it. The guard lives in the store,
because that is the only place that can tell the two writes apart.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reschedule
from rotessa.errors import ConflictError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_write_from_a_stale_read_is_refused(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    stale = visit_store.get(desk, visit.id)
    visit_store.update(
        desk,
        visit.id,
        {"updated_at": store_instant(CLOCK.now() + timedelta(minutes=5))},
        expected_updated_at=stale.updated_at,
    )

    with pytest.raises(ConflictError) as caught:
        visit_store.update(
            desk,
            visit.id,
            {"updated_at": store_instant(CLOCK.now() + timedelta(minutes=9))},
            expected_updated_at=stale.updated_at,
        )

    assert "changed while you were working" in str(caught.value)


def test_a_write_from_a_fresh_read_goes_through(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    fresh = visit_store.get(desk, visit.id)

    visit_store.update(
        desk,
        visit.id,
        {"updated_at": store_instant(CLOCK.now() + timedelta(minutes=5))},
        expected_updated_at=fresh.updated_at,
    )

    assert visit_store.get(desk, visit.id).updated_at > fresh.updated_at


def test_two_moves_in_a_row_still_work(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)

    reschedule.move(
        desk,
        CLOCK,
        visit_id=visit.id,
        window_start=11 * 60,
        window_end=12 * 60,
        actor="manager",
    )
    moved = reschedule.move(
        desk,
        CLOCK,
        visit_id=visit.id,
        window_start=13 * 60,
        window_end=14 * 60,
        actor="manager",
    )

    assert moved.window_start_minute == 13 * 60


def test_the_guard_is_opt_in_for_callers_that_hold_nothing(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)

    visit_store.update(desk, visit.id, {"updated_at": store_instant(CLOCK.now())})

    assert visit_store.get(desk, visit.id).id == visit.id
