"""Prescriptions, and the record of what happened to each dose.

Two rules shape this module, and both come from how care is inspected rather
than how it is scheduled.

**A dose is answered once.** The record for a medicine on a day is a fact. A
second answer is refused, because "given twice" and "corrected" must not look
the same in an audit.

**The answer belongs to the care that was there.** A dose is recorded against
the visit that delivered it, and only a visit that has actually started can
carry one: a dose marked given before the carer arrived is a record of nothing.
A dose with no visit at all is still recordable, because sometimes the carer
was there for another reason, and refusing that would push people to lie.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.domain.timeline import refuse_future
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus, VisitState
from rotessa.store import medication as med_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent, Visit

MINUTES_PER_DAY = 1440


@dataclass(frozen=True, slots=True)
class DueDose:
    """One medicine, one day, and whether anyone has said what happened."""

    medication: Medication
    client_reference: str
    due_minute: int
    event: MedicationEvent | None

    @property
    def recorded(self) -> bool:
        return self.event is not None

    @property
    def outcome(self) -> MedOutcome | None:
        return None if self.event is None else self.event.outcome


def prescribe(
    database: Database,
    clock: Clock,
    *,
    client_id: str,
    name: str,
    dose: str,
    route: MedRoute,
    due_minute: int,
    starts_on: date,
    actor: str,
    ends_on: date | None = None,
    instructions: str = "",
) -> Medication:
    """Put a medicine on a client's record."""
    client = party_store.get_client(database, client_id)
    if not name.strip():
        raise InputError("a medicine needs a name", context={"field": "name"})
    if not dose.strip():
        raise InputError("a medicine needs a dose", context={"field": "dose"})
    if not 0 <= due_minute < MINUTES_PER_DAY:
        raise InputError(
            "the dose time must be a minute of the day",
            context={"field": "due_minute", "value": str(due_minute)},
        )
    if ends_on is not None and ends_on < starts_on:
        raise InputError(
            "the medicine stops before it starts",
            context={"starts_on": starts_on.isoformat(), "ends_on": ends_on.isoformat()},
        )
    now = clock.now()
    medication = Medication(
        id=new_id("med", instant=now),
        client_id=client.id,
        name=name.strip(),
        dose=dose.strip(),
        route=route,
        due_minute=due_minute,
        starts_on=starts_on,
        ends_on=ends_on,
        instructions=instructions.strip(),
        status=MedStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )
    with database.transaction():
        med_store.insert_medication(database, medication)
        journal(
            database,
            clock,
            actor,
            action="medication.prescribe",
            entity="medication",
            entity_id=medication.id,
            detail={
                "client": client.reference,
                "name": medication.name,
                "dose": medication.dose,
                "starts_on": starts_on.isoformat(),
            },
        )
    return medication


def stop(
    database: Database,
    clock: Clock,
    *,
    medication_id: str,
    actor: str,
    on: date,
    reason: str = "",
) -> Medication:
    """Stop a medicine from a day, keeping the record of what it was."""
    medication = med_store.get_medication(database, medication_id)
    if medication.status is MedStatus.STOPPED:
        raise RuleError(
            "that medicine is already stopped",
            context={"medication_id": medication.id, "name": medication.name},
        )
    if on < medication.starts_on:
        raise InputError(
            "a medicine cannot stop before it starts",
            context={"starts_on": medication.starts_on.isoformat(), "on": on.isoformat()},
        )
    with database.transaction():
        med_store.update_medication(
            database,
            medication.id,
            {
                "status": str(MedStatus.STOPPED),
                "ends_on": on.isoformat(),
                "updated_at": store_instant(clock.now()),
            },
        )
        journal(
            database,
            clock,
            actor,
            action="medication.stop",
            entity="medication",
            entity_id=medication.id,
            detail={"name": medication.name, "on": on.isoformat(), "reason": reason.strip()},
        )
    return med_store.get_medication(database, medication.id)


def _visit_for(database: Database, visit_id: str, *, client_id: str) -> Visit:
    visit = visit_store.get(database, visit_id)
    if visit.client_id != client_id:
        raise RuleError(
            "that visit is for a different client",
            hint="record the dose against a visit for the same client",
            context={"visit_id": visit.id},
        )
    if visit.state is VisitState.PLANNED or visit.state is VisitState.ASSIGNED:
        raise RuleError(
            "that visit has not started",
            hint="a dose is recorded once the carer is there",
            context={"visit_id": visit.id, "state": str(visit.state)},
        )
    return visit


def record(
    database: Database,
    clock: Clock,
    *,
    medication_id: str,
    outcome: MedOutcome,
    actor: str,
    visit_id: str | None = None,
    on: date | None = None,
    note: str = "",
) -> MedicationEvent:
    """Record what happened to one dose on one day."""
    medication = med_store.get_medication(database, medication_id)
    visit = (
        None if visit_id is None else _visit_for(database, visit_id, client_id=medication.client_id)
    )
    due_on = on or (visit.visit_date if visit is not None else clock.today())
    refuse_future(
        due_on,
        today=clock.today(),
        field="due_on",
        message="a dose cannot be recorded for a day that has not happened",
        hint="record the dose on the day the carer gave it",
    )
    if not medication.covers(due_on):
        raise RuleError(
            "that medicine is not in force on that day",
            hint="check the prescription's dates before recording a dose",
            context={
                "name": medication.name,
                "due_on": due_on.isoformat(),
                "starts_on": medication.starts_on.isoformat(),
            },
        )
    existing = med_store.event_for(database, medication.id, due_on)
    if existing is not None:
        raise RuleError(
            "that dose already has an answer for that day",
            hint="a dose is recorded once; a correction is a new note, not a second answer",
            context={"name": medication.name, "due_on": due_on.isoformat()},
        )
    event = MedicationEvent(
        id=new_id("mev", instant=clock.now()),
        medication_id=medication.id,
        client_id=medication.client_id,
        visit_id=None if visit is None else visit.id,
        due_on=due_on,
        outcome=outcome,
        note=note.strip(),
        recorded_at=clock.now(),
        recorded_by=actor,
    )
    with database.transaction():
        med_store.insert_event(database, event)
        journal(
            database,
            clock,
            actor,
            action="medication.record",
            entity="medication",
            entity_id=medication.id,
            detail={
                "name": medication.name,
                "due_on": due_on.isoformat(),
                "outcome": str(outcome),
                "visit_id": event.visit_id,
            },
        )
    return event


def due(database: Database, *, on: date) -> list[DueDose]:
    """Every dose due on a day, with the answer if there is one."""
    doses: list[DueDose] = []
    for medication in med_store.active_on(database, on):
        client = party_store.get_client(database, medication.client_id)
        doses.append(
            DueDose(
                medication=medication,
                client_reference=client.reference,
                due_minute=medication.due_minute,
                event=med_store.event_for(database, medication.id, on),
            )
        )
    return doses


@dataclass(frozen=True, slots=True)
class AdherenceRow:
    """How a client's medication record held up over a period."""

    client_reference: str
    due: int
    given: int
    refused: int
    withheld: int
    unavailable: int
    unrecorded: int

    @property
    def recorded(self) -> int:
        return self.given + self.refused + self.withheld + self.unavailable

    @property
    def adherence_bp(self) -> int:
        """Doses answered, as basis points of doses due."""
        if self.due == 0:
            return 10_000
        return round(self.recorded * 10_000 / self.due)


def adherence(database: Database, *, start: date, end: date) -> list[AdherenceRow]:
    """Count, per client, what happened to every dose that fell in a period.

    A dose is due on a day if the prescription was in force that day, so a
    medicine stopped half way through the period is only counted while it was
    live. An unanswered dose is counted as a gap rather than assumed given:
    the report exists to show the gaps.
    """
    if end < start:
        raise InputError(
            "the period ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    answers = {
        (event.medication_id, event.due_on): event
        for event in med_store.events_between(database, start=start, end=end)
    }
    counts: dict[str, dict[str, int]] = {}
    day_on = start
    while day_on <= end:
        for medication in med_store.in_force_between(database, start=day_on, end=day_on):
            if not medication.covers(day_on):
                continue
            client = party_store.get_client(database, medication.client_id)
            tally = counts.setdefault(
                client.reference,
                {
                    "due": 0,
                    "given": 0,
                    "refused": 0,
                    "withheld": 0,
                    "unavailable": 0,
                    "unrecorded": 0,
                },
            )
            tally["due"] += 1
            event = answers.get((medication.id, day_on))
            if event is None:
                tally["unrecorded"] += 1
            else:
                tally[str(event.outcome)] += 1
        day_on = date.fromordinal(day_on.toordinal() + 1)
    return [
        AdherenceRow(
            client_reference=reference,
            due=tally["due"],
            given=tally["given"],
            refused=tally["refused"],
            withheld=tally["withheld"],
            unavailable=tally["unavailable"],
            unrecorded=tally["unrecorded"],
        )
        for reference, tally in sorted(counts.items())
    ]


def unrecorded(database: Database, *, on: date) -> list[DueDose]:
    """The doses due on a day that nobody has answered for."""
    return [dose for dose in due(database, on=on) if not dose.recorded]
