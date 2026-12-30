"""A carer who never works a given weekday, and what the rota does about it.

Leave is a period; a pattern repeats. The rota has to read both, and it has to
say which one it hit, because a coordinator chasing an uncovered visit needs to
know whether to wait a week or find somebody now.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import carers, cover, coverage
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import CARER_ID, a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
# 2026-03-16 is a Monday, so a Tuesday visit is the day after.
MONDAY = date(2026, 3, 16)
TUESDAY = date(2026, 3, 17)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def test_a_pattern_is_recorded_and_read_back(desk: Database) -> None:
    carers.add_pattern(
        desk, CLOCK, carer_id=CARER_ID, weekday=1, note="college day", actor="manager"
    )

    assert carers.patterns(desk, CARER_ID) == [(1, "college day")]


def test_the_same_weekday_cannot_be_added_twice(desk: Database) -> None:
    carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=4, actor="manager")

    with pytest.raises(RuleError) as caught:
        carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=4, actor="manager")

    assert "already never works Fridays" in str(caught.value)


def test_a_weekday_outside_the_week_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=9, actor="manager")

    assert "0 (Monday) to 6 (Sunday)" in str(caught.value)


def test_the_pattern_removes_the_carer_from_that_weekday(desk: Database) -> None:
    carers.add_pattern(
        desk, CLOCK, carer_id=CARER_ID, weekday=1, note="college day", actor="manager"
    )
    visit = a_visit(desk, CLOCK.now(), day_on=TUESDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert available == []
    assert refused[0].reason == "never works Tuesdays: college day"


def test_the_pattern_leaves_the_other_days_alone(desk: Database) -> None:
    carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=1, actor="manager")
    visit = a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert [candidate.carer.reference for candidate in available] == ["CAR-001"]
    assert refused == []


def test_booked_leave_is_named_before_the_pattern(desk: Database) -> None:
    carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=1, actor="manager")
    carers.add_leave(
        desk,
        CLOCK,
        carer_id=CARER_ID,
        starts_on=TUESDAY,
        ends_on=TUESDAY,
        reason="flu",
        actor="manager",
    )
    visit = a_visit(desk, CLOCK.now(), day_on=TUESDAY, state=VisitState.PLANNED)

    _, refused = coverage.candidates(desk, visit)

    assert refused[0].reason == "unavailable: flu"


def test_cover_leaves_the_day_uncovered_with_the_pattern_as_the_reason(desk: Database) -> None:
    carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=1, actor="manager")
    a_visit(desk, CLOCK.now(), day_on=TUESDAY, state=VisitState.PLANNED)

    result = cover.cover(desk, CLOCK, start=TUESDAY, end=TUESDAY, actor="manager")

    assert result.assigned == ()
    assert result.uncovered[0][2] == "never works Tuesdays"


def test_a_pattern_over_booked_visits_is_refused(desk: Database) -> None:
    """Leave refuses to strand visits, so a weekly pattern must refuse the same way."""
    a_visit(desk, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    with pytest.raises(RuleError) as caught:
        carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=1, actor="manager")

    assert "already has 1 visit(s) on Tuesdays" in caught.value.message
    assert "--release" in (caught.value.hint or "")
    assert carers.patterns(desk, CARER_ID) == []


def test_a_pattern_can_release_the_visits_it_strands(desk: Database) -> None:
    visit = a_visit(desk, CLOCK.now(), day_on=TUESDAY, state=VisitState.ASSIGNED)

    result = carers.add_pattern(
        desk, CLOCK, carer_id=CARER_ID, weekday=1, actor="manager", release_visits=True
    )

    assert result.affected == 1
    assert result.released_visit_ids == (visit.id,)
    assert carers.patterns(desk, CARER_ID) == [(1, "")]


def test_a_pattern_ignores_visits_outside_the_horizon(desk: Database) -> None:
    far = MONDAY + timedelta(weeks=carers.PATTERN_HORIZON_WEEKS + 4)
    a_visit(desk, CLOCK.now(), day_on=far, state=VisitState.ASSIGNED)

    result = carers.add_pattern(desk, CLOCK, carer_id=CARER_ID, weekday=0, actor="manager")

    assert result.affected == 0
