"""Supervision: the conversation, its rhythm, and what the report chases.

A carer with nothing on record is reported as missing rather than refused, and
the next date is what was written down rather than what a formula assumed.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision
from rotessa.errors import DuplicateError, InputError
from rotessa.specs.enums import SupervisionKind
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
        "kind": SupervisionKind.ONE_TO_ONE,
        "held_on": MONDAY,
        "supervisor": "practice lead",
        "actor": "manager",
    }
    fields.update(kwargs)
    return supervision.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_supervision_is_recorded_with_its_next_date(desk: Database) -> None:
    held = record(desk)

    assert held.next_due_on == MONDAY + timedelta(days=56)
    assert supervision.held_by(desk, CARER_ID) == [held]


def test_the_next_date_can_be_agreed_sooner(desk: Database) -> None:
    held = record(desk, next_due_on=MONDAY + timedelta(days=21))

    assert held.next_due_on == MONDAY + timedelta(days=21)


def test_a_supervision_needs_a_supervisor(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, supervisor="   ")

    assert "needs the person who held it" in str(caught.value)


def test_a_future_supervision_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, held_on=CLOCK.now().date() + timedelta(days=1))

    assert "cannot be dated in the future" in str(caught.value)


def test_the_next_date_must_be_after_the_one_held(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, next_due_on=MONDAY)

    assert "on or before" in str(caught.value)


def test_the_same_conversation_cannot_be_recorded_twice(desk: Database) -> None:
    record(desk)

    with pytest.raises(DuplicateError) as caught:
        record(desk)

    assert "already has" in str(caught.value)


def test_a_carer_with_nothing_on_record_is_missing(desk: Database) -> None:
    rows = supervision.outstanding(desk, as_of=MONDAY)

    assert {row.state for row in rows} == {"missing"}
    assert {row.kind for row in rows} == set(supervision.EXPECTED_KINDS)


def test_an_overdue_supervision_is_reported(desk: Database) -> None:
    record(desk, kind=SupervisionKind.APPRAISAL, held_on=MONDAY)

    rows = supervision.outstanding(desk, as_of=MONDAY + timedelta(days=400))

    appraisal = next(row for row in rows if row.kind is SupervisionKind.APPRAISAL)
    assert appraisal.state == "overdue"
    assert (
        appraisal.days_left == (MONDAY + timedelta(days=365) - (MONDAY + timedelta(days=400))).days
    )


def test_the_warning_window_brings_a_future_date_forward(desk: Database) -> None:
    record(desk, kind=SupervisionKind.APPRAISAL, held_on=MONDAY)
    record(desk, kind=SupervisionKind.ONE_TO_ONE, held_on=MONDAY)

    soon = supervision.needs_attention(desk, as_of=MONDAY + timedelta(days=50), within_days=14)
    later = supervision.needs_attention(desk, as_of=MONDAY + timedelta(days=50), within_days=0)

    assert any(row.kind is SupervisionKind.ONE_TO_ONE for row in soon)
    assert all(row.state != "due" for row in later)
