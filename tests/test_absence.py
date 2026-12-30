"""Absence: how long a carer was away, and the conversation before they return.

The rule the register exists for is the one at the bottom: a long absence cannot
be closed without a return-to-work interview, and the refusal says what is
missing rather than just saying no.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import absence
from rotessa.errors import DuplicateError, InputError
from rotessa.specs.enums import AbsenceKind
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
        "kind": AbsenceKind.SICKNESS,
        "starts_on": MONDAY,
        "actor": "manager",
    }
    fields.update(kwargs)
    return absence.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_an_absence_is_open_until_it_is_closed(desk: Database) -> None:
    held = record(desk)

    assert held.is_open
    assert held.days(as_of=MONDAY) == 1
    assert absence.for_carer(desk, CARER_ID) == [held]


def test_an_absence_cannot_start_in_the_future(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, starts_on=CLOCK.now().date() + timedelta(days=1))

    assert "future" in str(caught.value)


def test_an_absence_cannot_end_before_it_starts(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, ends_on=date(2026, 3, 1))

    assert "before it starts" in str(caught.value)


def test_one_absence_per_start_day(desk: Database) -> None:
    record(desk)

    with pytest.raises(DuplicateError):
        record(desk)


def test_a_short_absence_closes_without_an_interview(desk: Database) -> None:
    held = record(desk)

    closed = absence.close(
        desk, CLOCK, absence_id=held.id, ended_on=date(2026, 3, 3), actor="manager"
    )

    assert closed.ends_on == date(2026, 3, 3)
    assert closed.return_to_work_on is None
    assert closed.days(as_of=date(2026, 3, 3)) == 2


def test_a_long_absence_needs_a_return_to_work_interview(desk: Database) -> None:
    held = record(desk)

    with pytest.raises(InputError) as caught:
        absence.close(desk, CLOCK, absence_id=held.id, ended_on=date(2026, 3, 12), actor="manager")

    assert "return-to-work interview" in str(caught.value)
    assert "11 days" in str(caught.value)


def test_the_interview_must_name_who_held_it(desk: Database) -> None:
    held = record(desk)

    with pytest.raises(InputError) as caught:
        absence.close(
            desk,
            CLOCK,
            absence_id=held.id,
            ended_on=date(2026, 3, 12),
            interviewed_on=date(2026, 3, 12),
            actor="manager",
        )

    assert "who held it" in str(caught.value)


def test_a_long_absence_closes_with_the_interview_recorded(desk: Database) -> None:
    held = record(desk)

    closed = absence.close(
        desk,
        CLOCK,
        absence_id=held.id,
        ended_on=date(2026, 3, 12),
        interviewed_on=date(2026, 3, 12),
        interviewed_by="practice lead",
        actor="manager",
    )

    assert closed.return_to_work_on == date(2026, 3, 12)
    assert closed.interviewed_by == "practice lead"
    assert closed.days(as_of=date(2026, 3, 12)) == 11


def test_a_closed_absence_is_not_closed_twice(desk: Database) -> None:
    held = record(desk)
    absence.close(desk, CLOCK, absence_id=held.id, ended_on=date(2026, 3, 3), actor="manager")

    with pytest.raises(InputError) as caught:
        absence.close(desk, CLOCK, absence_id=held.id, ended_on=date(2026, 3, 4), actor="manager")

    assert "already closed" in str(caught.value)


def test_a_carer_away_today_is_reported_as_away(desk: Database) -> None:
    held = record(desk)

    rows = absence.outstanding(desk, as_of=date(2026, 3, 5))

    assert [(row.absence_id, row.state, row.days) for row in rows] == [(held.id, "away", 4)]


def test_an_absence_past_its_interview_is_reported(desk: Database) -> None:
    record(desk, ends_on=date(2026, 3, 12))

    rows = absence.outstanding(desk, as_of=date(2026, 3, 16))

    assert [row.state for row in rows] == ["interview_due"]


def test_a_run_of_short_absences_is_a_pattern(desk: Database) -> None:
    for day in (date(2026, 2, 2), date(2026, 2, 16), date(2026, 3, 2)):
        record(desk, starts_on=day, ends_on=day)

    rows = absence.outstanding(desk, as_of=date(2026, 3, 16))

    assert [row.state for row in rows] == ["pattern"]
    assert rows[0].starts_on == date(2026, 3, 2)


def test_an_interview_can_be_recorded_after_the_absence_closed(desk: Database) -> None:
    held = record(desk, ends_on=date(2026, 3, 12))

    interviewed = absence.interview(
        desk,
        CLOCK,
        absence_id=held.id,
        interviewed_on=date(2026, 3, 13),
        interviewed_by="practice lead",
        actor="manager",
    )

    assert interviewed.return_to_work_on == date(2026, 3, 13)
    assert absence.outstanding(desk, as_of=date(2026, 3, 16)) == []


def test_an_interview_is_not_recorded_twice(desk: Database) -> None:
    held = record(desk, ends_on=date(2026, 3, 12))
    absence.interview(
        desk,
        CLOCK,
        absence_id=held.id,
        interviewed_on=date(2026, 3, 13),
        interviewed_by="practice lead",
        actor="manager",
    )

    with pytest.raises(DuplicateError):
        absence.interview(
            desk,
            CLOCK,
            absence_id=held.id,
            interviewed_on=date(2026, 3, 14),
            interviewed_by="practice lead",
            actor="manager",
        )


def test_an_interview_cannot_be_recorded_while_the_carer_is_away(desk: Database) -> None:
    held = record(desk)

    with pytest.raises(InputError) as caught:
        absence.interview(
            desk,
            CLOCK,
            absence_id=held.id,
            interviewed_on=date(2026, 3, 10),
            interviewed_by="practice lead",
            actor="manager",
        )

    assert "still away" in str(caught.value)
