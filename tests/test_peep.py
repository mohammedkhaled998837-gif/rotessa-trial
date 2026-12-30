"""The evacuation plan: the ways out, who is told, and whether it is current.

An inspection asks whether the client has one and whether it is current. The
plan is replaced when reviewed rather than appended to, because a carer reads one
route out of the building.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import peep
from rotessa.errors import InputError
from rotessa.store.database import Database
from tests.factories import CLIENT_ID, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def record(desk: Database, **kwargs: object):
    fields: dict[str, object] = {
        "client_id": CLIENT_ID,
        "exits": "front door, then the ramp to the car park",
        "reviewed_on": MONDAY,
        "lives_alone": False,
        "actor": "manager",
    }
    fields.update(kwargs)
    return peep.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_plan_is_recorded_and_read_back(desk: Database) -> None:
    held = record(desk, key_access="key safe by the door, 1234")

    assert peep.for_client(desk, CLIENT_ID) == held
    assert held.key_access == "key safe by the door, 1234"


def test_a_plan_needs_a_way_out(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, exits="  ")

    assert "way out" in str(caught.value)


def test_a_plan_cannot_be_reviewed_in_the_future(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, reviewed_on=CLOCK.now().date() + timedelta(days=1))

    assert "future" in str(caught.value)


def test_a_client_who_lives_alone_needs_somebody_to_ring(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, lives_alone=True)

    assert "somebody to ring" in str(caught.value)


def test_a_review_replaces_the_plan(desk: Database) -> None:
    record(desk, exits="back door only")
    later = record(desk, exits="front door, then the ramp", reviewed_on=date(2026, 3, 10))

    assert peep.for_client(desk, CLIENT_ID) == later
    assert later.exits == "front door, then the ramp"


def test_a_client_with_no_plan_is_reported_as_missing(desk: Database) -> None:
    rows = peep.outstanding(desk, as_of=MONDAY)

    assert [row.state for row in rows] == ["missing"]


def test_a_plan_older_than_a_year_is_stale(desk: Database) -> None:
    record(desk, reviewed_on=date(2025, 1, 6))

    rows = peep.outstanding(desk, as_of=MONDAY)

    assert [row.state for row in rows] == ["stale"]
    assert rows[0].days_since_review == 420


def test_a_current_plan_is_not_a_gap(desk: Database) -> None:
    record(desk, reviewed_on=MONDAY)

    assert peep.gaps(desk, as_of=MONDAY) == []
