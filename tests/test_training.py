"""The training matrix: what a carer holds, and what an inspection would mark.

The interesting cells are the ones nobody recorded: a course that was never done
and a certificate that quietly lapsed look the same to a rota and different to an
inspector, so the matrix keeps them apart.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import training
from rotessa.errors import DuplicateError, InputError
from rotessa.specs.enums import TrainingCourse
from rotessa.store.database import Database
from tests.factories import CARER_ID, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def record(desk: Database, **kwargs: object):
    fields: dict[str, object] = {
        "carer_id": CARER_ID,
        "course": TrainingCourse.SAFEGUARDING,
        "completed_on": MONDAY,
        "actor": "manager",
    }
    fields.update(kwargs)
    return training.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_completed_course_is_recorded(desk: Database) -> None:
    held = record(desk, expires_on=MONDAY + timedelta(days=365))

    assert held in training.for_carer(desk, CARER_ID)
    assert training.current(desk, CARER_ID, TrainingCourse.SAFEGUARDING, as_of=MONDAY)


def test_a_course_cannot_be_completed_in_the_future(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, completed_on=CLOCK.now().date() + timedelta(days=1))

    assert "future" in str(caught.value)


def test_a_course_cannot_expire_before_it_was_completed(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, expires_on=MONDAY)

    assert "expires on or before" in str(caught.value)


def test_the_same_course_on_the_same_day_is_refused(desk: Database) -> None:
    record(desk)

    with pytest.raises(DuplicateError):
        record(desk)


def test_a_renewal_replaces_what_the_carer_holds(desk: Database) -> None:
    record(desk, completed_on=date(2025, 3, 3), expires_on=date(2026, 3, 3))
    renewal = record(desk, completed_on=MONDAY, expires_on=date(2027, 3, 2))

    assert training.current(desk, CARER_ID, TrainingCourse.SAFEGUARDING, as_of=CLOCK.now().date())
    assert training.next_renewal(desk, CARER_ID, as_of=CLOCK.now().date()) == renewal.expires_on


def test_a_lapsed_course_is_not_current(desk: Database) -> None:
    record(desk, completed_on=date(2025, 3, 3), expires_on=date(2026, 3, 3))

    assert not training.current(
        desk, CARER_ID, TrainingCourse.SAFEGUARDING, as_of=date(2026, 3, 10)
    )
    assert training.next_renewal(desk, CARER_ID, as_of=date(2026, 3, 10)) is None


def test_a_course_with_no_expiry_stays_current(desk: Database) -> None:
    record(desk)

    assert training.current(desk, CARER_ID, TrainingCourse.SAFEGUARDING, as_of=date(2030, 1, 1))


def test_the_matrix_separates_missing_from_lapsed(desk: Database) -> None:
    record(desk, completed_on=date(2025, 3, 3), expires_on=date(2026, 3, 3))

    rows = training.matrix(desk, as_of=CLOCK.now().date())
    by_course = {row.course: row.state for row in rows}

    assert by_course[TrainingCourse.SAFEGUARDING] == "expired"
    assert by_course[TrainingCourse.MEDICATION] == "missing"
    assert len(rows) == len(training.MANDATORY_COURSES)


def test_a_certificate_inside_the_window_is_expiring(desk: Database) -> None:
    record(desk, expires_on=CLOCK.now().date() + timedelta(days=10))

    rows = training.matrix(desk, as_of=CLOCK.now().date())

    safeguarding = next(row for row in rows if row.course is TrainingCourse.SAFEGUARDING)
    assert safeguarding.state == "expiring"
    assert safeguarding.days_left == 10


def test_the_gaps_are_the_cells_an_inspection_marks(desk: Database) -> None:
    for course in training.MANDATORY_COURSES:
        record(desk, course=course, expires_on=date(2027, 1, 1))
    record(desk, course=TrainingCourse.FOOD_HYGIENE, completed_on=date(2025, 1, 6))

    assert training.gaps(desk, as_of=CLOCK.now().date()) == []
