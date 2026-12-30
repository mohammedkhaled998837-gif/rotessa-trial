"""Continuity and travel: who gets offered a visit, and when they can get there."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import continuity, coverage, status
from rotessa.domain.continuity import travel_conflict, usual_carer
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 8, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_usual_carer_is_the_last_one_who_delivered(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    assert usual_carer(database, client_id="cli_1", before=MONDAY + timedelta(days=1)) == "car_1"


def test_usual_carer_ignores_visits_that_did_not_happen(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)
    assert usual_carer(database, client_id="cli_1", before=MONDAY + timedelta(days=1)) is None


def test_usual_carer_does_not_count_a_later_visit(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=7), state=VisitState.COMPLETED)
    assert usual_carer(database, client_id="cli_1", before=MONDAY) is None


def test_travel_conflict_finds_the_visit_in_the_way(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    candidate = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    clash = travel_conflict(
        database, carer_id="car_1", day_on=MONDAY, visit=candidate, gap_minutes=15
    )
    assert clash is not None
    assert clash.id != candidate.id


def test_travel_conflict_allows_a_visit_after_the_gap(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    planned = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    visit_store.update(
        database,
        planned.id,
        {"window_start_minute": 615, "window_end_minute": 675},
    )
    refreshed = visit_store.get(database, planned.id)
    assert (
        travel_conflict(database, carer_id="car_1", day_on=MONDAY, visit=refreshed, gap_minutes=15)
        is None
    )


def test_negative_travel_gap_is_refused(database: Database, seeded: None) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    with pytest.raises(InputError):
        travel_conflict(database, carer_id="car_1", day_on=MONDAY, visit=visit, gap_minutes=-1)


def test_continuity_report_measures_the_usual_carer(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    a_visit(
        database,
        CLOCK.now(),
        day_on=MONDAY + timedelta(days=7),
        state=VisitState.COMPLETED,
    )
    rows = continuity.continuity_report(database, start=MONDAY, end=MONDAY + timedelta(days=7))
    assert len(rows) == 1
    assert rows[0].client_reference == "CLI-0001"
    assert rows[0].visits == 2
    assert rows[0].with_usual_carer == 1
    assert rows[0].continuity_bp == 5_000


def test_cover_prefers_the_clients_usual_carer(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    pending = a_visit(
        database,
        CLOCK.now(),
        day_on=MONDAY + timedelta(days=7),
        state=VisitState.PLANNED,
    )
    available, _ = coverage.candidates(database, pending)
    assert available[0].carer.id == "car_1"


def test_a_client_with_visits_on_the_books_cannot_be_closed(database: Database) -> None:
    from rotessa.errors import RuleError
    from rotessa.specs.enums import ClientStatus, VisitState

    seed_desk(database, CLOCK.now())
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.ASSIGNED)
    with pytest.raises(RuleError):
        status.set_client_status(
            database,
            CLOCK,
            client_id="cli_1",
            status=ClientStatus.CLOSED,
            actor="manager",
            reason="care ended",
        )
    closed = status.set_client_status(
        database,
        CLOCK,
        client_id="cli_1",
        status=ClientStatus.CLOSED,
        actor="manager",
        release_visits=True,
        reason="care ended",
    )
    assert closed.status is ClientStatus.CLOSED
