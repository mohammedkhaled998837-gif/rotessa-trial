"""The gap list: which visits have nobody, and the one reason why."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import gaps
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 7, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_a_visit_with_nobody_is_listed_with_a_reason(database: Database, seeded: None) -> None:
    carer_store.add_skill(database, "car_1", "personal_care")
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    rows = gaps.unassigned(database, start=MONDAY, end=MONDAY)
    assert len(rows) == 1
    assert rows[0].visit_id == visit.id
    assert rows[0].client_reference == "CLI-0001"
    assert "free" in rows[0].reason
    assert rows[0].eligible_carers == 1


def test_the_reason_is_the_carer_refusal_when_nobody_can_take_it(
    database: Database, seeded: None
) -> None:
    carer = carer_store.get(database, "car_1")
    carer_store.update(database, carer.id, {"status": "inactive"})
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    rows = gaps.unassigned(database, start=MONDAY, end=MONDAY)
    assert rows[0].eligible_carers == 0
    assert rows[0].reason


def test_an_assigned_visit_is_not_a_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    assert gaps.unassigned(database, start=MONDAY, end=MONDAY) == []


def test_a_completed_visit_is_not_a_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    assert gaps.unassigned(database, start=MONDAY, end=MONDAY) == []


def test_gaps_refuse_a_backwards_window(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        gaps.unassigned(database, start=MONDAY, end=MONDAY - timedelta(days=1))


def test_gaps_span_the_window(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    a_visit(
        database,
        CLOCK.now(),
        day_on=MONDAY + timedelta(days=2),
        state=VisitState.PLANNED,
        minutes=45,
    )
    rows = gaps.unassigned(database, start=MONDAY, end=MONDAY + timedelta(days=2))
    assert len(rows) == 2
    assert rows[0].visit_date < rows[1].visit_date
