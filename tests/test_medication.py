"""Medication: a prescription is an instruction, a dose record is a fact."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import medication as med_service
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus, VisitState
from rotessa.store import medication as med_store
from rotessa.store.database import Database
from rotessa.store.records import MedicationEvent
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


LATER = FrozenClock(datetime(2026, 3, 6, 9, 0, tzinfo=timezone.utc))


def answer(
    database: Database,
    medication_id: str,
    outcome: MedOutcome = MedOutcome.GIVEN,
    *,
    clock: FrozenClock = CLOCK,
    **kwargs: object,
) -> MedicationEvent:
    """Record one dose, the way a carer does at the end of a visit.

    A dose is a fact, so the clock it is recorded at has to be on or after the day it was due.
    """
    return med_service.record(
        database,
        clock,
        medication_id=medication_id,
        outcome=outcome,
        actor="carer",
        **kwargs,  # type: ignore[arg-type]
    )


@pytest.fixture
def metformin(database: Database, seeded: None) -> str:
    """One daily dose, in force from before the rota week."""
    medication = med_service.prescribe(
        database,
        CLOCK,
        client_id="cli_1",
        name="Metformin",
        dose="500mg",
        route=MedRoute.ORAL,
        due_minute=8 * 60,
        starts_on=date(2026, 3, 1),
        actor="nurse",
    )
    return medication.id


def test_a_prescribed_medicine_is_due_the_next_day(database: Database, metformin: str) -> None:
    doses = med_service.due(database, on=MONDAY)
    assert len(doses) == 1
    assert doses[0].medication.id == metformin
    assert doses[0].client_reference == "CLI-0001"
    assert doses[0].recorded is False
    assert med_service.unrecorded(database, on=MONDAY) == doses


def test_recording_a_dose_answers_it(database: Database, metformin: str) -> None:
    answer(database, metformin)
    doses = med_service.due(database, on=MONDAY)
    assert doses[0].recorded is True
    assert doses[0].outcome is MedOutcome.GIVEN
    assert med_service.unrecorded(database, on=MONDAY) == []


def test_a_dose_is_answered_once(database: Database, metformin: str) -> None:
    med_service.record(
        database, CLOCK, medication_id=metformin, outcome=MedOutcome.GIVEN, actor="carer"
    )
    with pytest.raises(RuleError):
        med_service.record(
            database, CLOCK, medication_id=metformin, outcome=MedOutcome.REFUSED, actor="carer"
        )


def test_a_medicine_outside_its_dates_is_not_due(database: Database, metformin: str) -> None:
    assert med_service.due(database, on=date(2026, 2, 28)) == []


def test_recording_outside_the_prescription_is_refused(database: Database, metformin: str) -> None:
    with pytest.raises(RuleError):
        answer(database, metformin, on=date(2026, 2, 20))


def test_a_dose_is_recorded_against_a_visit_that_has_started(
    database: Database, metformin: str
) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.IN_PROGRESS)
    event = answer(database, metformin, visit_id=visit.id)
    assert event.visit_id == visit.id
    assert event.due_on == MONDAY


def test_a_visit_that_has_not_started_cannot_carry_a_dose(
    database: Database, metformin: str
) -> None:
    visit = a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.PLANNED)
    with pytest.raises(RuleError):
        answer(database, metformin, visit_id=visit.id)


def test_stopping_a_medicine_keeps_it_but_ends_it(database: Database, metformin: str) -> None:
    stopped = med_service.stop(
        database, CLOCK, medication_id=metformin, on=MONDAY, reason="course finished", actor="nurse"
    )
    assert stopped.status is MedStatus.STOPPED
    assert stopped.ends_on == MONDAY
    assert med_service.due(database, on=date(2026, 3, 3)) == []
    assert med_store.for_client(database, "cli_1") != []


def test_a_medicine_cannot_be_stopped_twice(database: Database, metformin: str) -> None:
    med_service.stop(database, CLOCK, medication_id=metformin, on=MONDAY, actor="nurse")
    with pytest.raises(RuleError):
        med_service.stop(database, CLOCK, medication_id=metformin, on=MONDAY, actor="nurse")


def test_a_dose_time_must_fall_inside_the_day(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        med_service.prescribe(
            database,
            CLOCK,
            client_id="cli_1",
            name="Metformin",
            dose="500mg",
            route=MedRoute.ORAL,
            due_minute=1_500,
            starts_on=MONDAY,
            actor="nurse",
        )


def test_adherence_counts_every_dose_in_the_period(database: Database, metformin: str) -> None:
    answer(database, metformin, on=date(2026, 3, 2))
    answer(database, metformin, MedOutcome.REFUSED, on=date(2026, 3, 3), clock=LATER)
    rows = med_service.adherence(database, start=date(2026, 3, 2), end=date(2026, 3, 5))
    assert len(rows) == 1
    assert rows[0].client_reference == "CLI-0001"
    assert rows[0].due == 4
    assert rows[0].given == 1
    assert rows[0].refused == 1
    assert rows[0].unrecorded == 2
    assert rows[0].adherence_bp == 5_000


def test_a_stopped_medicine_is_only_counted_while_it_was_live(
    database: Database, metformin: str
) -> None:
    med_service.stop(database, CLOCK, medication_id=metformin, on=date(2026, 3, 3), actor="nurse")
    rows = med_service.adherence(database, start=date(2026, 3, 1), end=date(2026, 3, 5))
    assert rows[0].due == 3
    assert rows[0].unrecorded == 3


def test_adherence_refuses_a_backwards_period(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        med_service.adherence(database, start=date(2026, 3, 5), end=date(2026, 3, 2))


def test_a_period_with_no_doses_reports_nothing(database: Database, seeded: None) -> None:
    assert med_service.adherence(database, start=MONDAY, end=MONDAY) == []
