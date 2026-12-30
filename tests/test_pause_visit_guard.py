"""A visit cannot be booked into a day the client's care is paused."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.errors import RuleError
from rotessa.specs.enums import VisitState
from rotessa.store import pauses as pause_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import ClientPause, Visit
from tests.factories import CLIENT_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
PAUSED_DAY = date(2026, 1, 7)
OUTSIDE = date(2026, 1, 20)


def a_pause(database: Database) -> None:
    """A pause on the client's care, recorded before anything is booked."""
    pause_store.insert(
        database,
        ClientPause(
            id="pau_1",
            client_id=CLIENT_ID,
            starts_on=date(2026, 1, 5),
            ends_on=date(2026, 1, 12),
            reason="in hospital for a hip",
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def a_visit(visit_id: str, day_on: date) -> Visit:
    """A visit for the seeded client on a day."""
    return Visit(
        id=visit_id,
        client_id=CLIENT_ID,
        plan_visit_id=None,
        carer_id=None,
        visit_date=day_on,
        window_start_minute=8 * 60,
        window_end_minute=9 * 60,
        duration_minutes=60,
        task="personal care",
        required_skill=None,
        state=VisitState.ASSIGNED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=CLOCK.now(),
        updated_at=CLOCK.now(),
    )


def test_booking_a_visit_into_a_pause_is_refused(database: Database, seeded: None) -> None:
    a_pause(database)

    with pytest.raises(RuleError) as caught:
        visit_store.insert(database, a_visit("vis_paused", PAUSED_DAY))

    assert "paused" in str(caught.value)


def test_booking_a_visit_outside_the_pause_is_allowed(database: Database, seeded: None) -> None:
    a_pause(database)

    visit_store.insert(database, a_visit("vis_after", OUTSIDE))

    assert visit_store.get(database, "vis_after").visit_date == OUTSIDE
