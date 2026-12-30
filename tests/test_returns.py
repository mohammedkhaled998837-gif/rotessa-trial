"""Returned medicine: what came back, why, and who took it off our hands.

The trail is what an inspection reads, so the interesting refusals are the ones
that keep it honest: no quantity, no reason, no name against it, or a day that
has not happened yet.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import returns
from rotessa.errors import InputError
from rotessa.specs.enums import ReturnMethod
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
        "medicine": "Amlodipine 5mg",
        "quantity": 28,
        "returned_on": MONDAY,
        "reason": "prescription stopped",
        "received_by": "Bellfield Pharmacy",
        "method": ReturnMethod.PHARMACY,
        "actor": "manager",
    }
    fields.update(kwargs)
    return returns.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_return_is_recorded_and_read_back(desk: Database) -> None:
    held = record(desk)

    assert returns.for_client(desk, CLIENT_ID) == [held]
    assert held.quantity == 28


def test_a_return_needs_a_quantity(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, quantity=0)

    assert "at least one" in str(caught.value)


def test_a_return_needs_a_reason(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, reason="   ")

    assert "needs a reason" in str(caught.value)


def test_a_return_needs_the_person_who_took_it(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, received_by="")

    assert "who took it" in str(caught.value)


def test_a_return_cannot_be_dated_in_the_future(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, returned_on=CLOCK.now().date() + timedelta(days=1))

    assert "future" in str(caught.value)


def test_a_return_names_the_medicine_that_came_back(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, medicine="  ")

    assert "medicine that came back" in str(caught.value)


def test_the_disposal_log_says_where_each_return_went(desk: Database) -> None:
    record(desk)
    record(
        desk,
        medicine="Furosemide 40mg",
        quantity=14,
        method=ReturnMethod.DISPOSAL,
        received_by="duty manager",
        returned_on=date(2026, 3, 9),
    )

    lines = returns.disposal_log(desk, start=MONDAY, end=date(2026, 3, 16))

    assert [line.medicine for line in lines] == ["Amlodipine 5mg", "Furosemide 40mg"]
    assert returns.by_method(lines) == [("disposal", 1), ("pharmacy", 1)]
