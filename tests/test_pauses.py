"""A paused client: no visits generated inside the pause, and none assignable.

The pause is not a plan change and not a cancellation, so the tests here check
that the plan survives it, that the rota skips the days inside it, and that a
visit which lands inside one says why nobody can take it.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import coverage, pauses
from rotessa.domain.roster import generate
from rotessa.errors import ConflictError, InputError, RuleError
from rotessa.specs.enums import PlanState, VisitState
from rotessa.store import plans as plan_store
from rotessa.store.database import Database
from rotessa.store.records import CarePlan, PlanVisit
from tests.factories import a_visit, a_visit_written_before_the_pause_guard, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 16)
WEDNESDAY = date(2026, 3, 18)


@pytest.fixture
def desk(database: Database) -> Database:
    client, _ = seed_desk(database, CLOCK.now())
    plan = CarePlan(
        id="pln_1",
        client_id=client.id,
        version=1,
        state=PlanState.ACTIVE,
        starts_on=MONDAY,
        ends_on=None,
        review_due_on=MONDAY + timedelta(days=90),
        created_at=CLOCK.now(),
        created_by="manager",
    )
    plan_store.insert_plan(database, plan)
    plan_store.insert_plan_visit(
        database,
        PlanVisit(
            id="plv_1",
            care_plan_id=plan.id,
            weekday=0,
            window_start_minute=9 * 60,
            window_end_minute=11 * 60,
            duration_minutes=60,
            required_skill=None,
            task="morning personal care",
        ),
    )
    return database


def test_a_pause_is_recorded_with_its_reason(desk: Database) -> None:
    recorded = pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=WEDNESDAY,
        reason="admitted to St James",
        actor="manager",
    )

    assert recorded.reason == "admitted to St James"
    assert pauses.pauses(desk, "cli_1") == [recorded]


def test_a_pause_needs_a_reason(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        pauses.pause(
            desk,
            CLOCK,
            client_id="cli_1",
            starts_on=MONDAY,
            ends_on=WEDNESDAY,
            reason="  ",
            actor="manager",
        )

    assert "needs a reason" in str(caught.value)


def test_a_pause_that_ends_before_it_starts_is_refused(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        pauses.pause(
            desk,
            CLOCK,
            client_id="cli_1",
            starts_on=WEDNESDAY,
            ends_on=MONDAY,
            reason="hospital",
            actor="manager",
        )

    assert "ends before it starts" in str(caught.value)


def test_two_overlapping_pauses_are_refused(desk: Database) -> None:
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=WEDNESDAY,
        reason="hospital",
        actor="manager",
    )

    with pytest.raises(ConflictError) as caught:
        pauses.pause(
            desk,
            CLOCK,
            client_id="cli_1",
            starts_on=WEDNESDAY,
            ends_on=WEDNESDAY + timedelta(days=2),
            reason="respite",
            actor="manager",
        )

    assert "already paused" in str(caught.value)


def test_the_rota_generates_nothing_inside_the_pause(desk: Database) -> None:
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=WEDNESDAY,
        reason="hospital",
        actor="manager",
    )

    result = generate(
        desk,
        CLOCK,
        client_reference="CLI-0001",
        start=MONDAY,
        end=MONDAY + timedelta(days=6),
        actor="manager",
    )

    # The plan asks for Mondays; the paused Monday is skipped and counted.
    assert result.created == ()
    assert result.paused == 1


def test_a_visit_inside_the_pause_cannot_be_covered(desk: Database) -> None:
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=WEDNESDAY,
        reason="hospital",
        actor="manager",
    )
    visit = a_visit_written_before_the_pause_guard(
        desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED
    )

    available, refused = coverage.candidates(desk, visit)

    assert available == []
    assert refused[0].reason == "care is paused until 2026-03-18: hospital"


def test_a_visit_inside_the_pause_cannot_be_assigned_by_name(desk: Database) -> None:
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=WEDNESDAY,
        reason="hospital",
        actor="manager",
    )
    visit = a_visit_written_before_the_pause_guard(
        desk, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED
    )

    with pytest.raises(RuleError) as caught:
        coverage.assign(desk, CLOCK, visit_id=visit.id, carer_reference="CAR-001", actor="manager")

    assert "paused until" in str(caught.value)


def test_the_day_after_the_pause_is_ordinary_again(desk: Database) -> None:
    pauses.pause(
        desk,
        CLOCK,
        client_id="cli_1",
        starts_on=MONDAY,
        ends_on=MONDAY,
        reason="hospital",
        actor="manager",
    )
    visit = a_visit(desk, CLOCK.now(), day_on=WEDNESDAY, state=VisitState.PLANNED)

    available, refused = coverage.candidates(desk, visit)

    assert [candidate.carer.reference for candidate in available] == ["CAR-001"]
    assert refused == []
