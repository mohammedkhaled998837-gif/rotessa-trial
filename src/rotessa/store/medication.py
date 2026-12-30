"""Reading and writing prescriptions and their administration records."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from sqlite3 import Row

from rotessa.errors import NotFoundError
from rotessa.specs.enums import MedOutcome, MedRoute, MedStatus
from rotessa.store.coerce import day, instant, maybe_day, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Medication, MedicationEvent
from rotessa.store.rows import RowLike
from rotessa.store.sql import assign_clause, checked_columns, insert_row

_MED_COLUMNS = (
    "id, client_id, name, dose, route, due_minute, starts_on, ends_on, instructions, status, "
    "created_at, updated_at"
)
_EVENT_COLUMNS = (
    "id, medication_id, client_id, visit_id, due_on, outcome, note, recorded_at, recorded_by"
)

_MED_UPDATABLE = frozenset({"ends_on", "instructions", "status", "updated_at"})


def med_to_record(row: RowLike) -> Medication:
    return Medication(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        name=str(row["name"]),
        dose=str(row["dose"]),
        route=MedRoute(str(row["route"])),
        due_minute=int(row["due_minute"]),
        starts_on=day(row["starts_on"], column="starts_on"),
        ends_on=maybe_day(row["ends_on"], column="ends_on"),
        instructions=str(row["instructions"]),
        status=MedStatus(str(row["status"])),
        created_at=instant(row["created_at"], column="created_at"),
        updated_at=instant(row["updated_at"], column="updated_at"),
    )


def event_to_record(row: RowLike) -> MedicationEvent:
    visit_id = row["visit_id"]
    return MedicationEvent(
        id=str(row["id"]),
        medication_id=str(row["medication_id"]),
        client_id=str(row["client_id"]),
        visit_id=None if visit_id is None else str(visit_id),
        due_on=day(row["due_on"], column="due_on"),
        outcome=MedOutcome(str(row["outcome"])),
        note=str(row["note"]),
        recorded_at=instant(row["recorded_at"], column="recorded_at"),
        recorded_by=str(row["recorded_by"]),
    )


def insert_medication(database: Database, medication: Medication) -> None:
    insert_row(
        database,
        "medications",
        _MED_COLUMNS,
        (
            medication.id,
            medication.client_id,
            medication.name,
            medication.dose,
            str(medication.route),
            medication.due_minute,
            store_day(medication.starts_on),
            None if medication.ends_on is None else store_day(medication.ends_on),
            medication.instructions,
            str(medication.status),
            store_instant(medication.created_at),
            store_instant(medication.updated_at),
        ),
    )


def get_medication(database: Database, medication_id: str) -> Medication:
    row = database.query_one(
        f"SELECT {_MED_COLUMNS} FROM medications WHERE id = ?", (medication_id,)
    )
    if row is None:
        raise NotFoundError("no such medication", context={"medication_id": medication_id})
    return med_to_record(row)


def update_medication(
    database: Database, medication_id: str, changes: Mapping[str, object]
) -> None:
    columns = checked_columns(changes, _MED_UPDATABLE)
    values = [changes[column] for column in columns]
    database.execute(
        f"UPDATE medications SET {assign_clause(columns)} WHERE id = ?",
        (*values, medication_id),
    )


def for_client(
    database: Database, client_id: str, *, active_only: bool = False
) -> list[Medication]:
    clause = " AND status = 'active'" if active_only else ""
    rows = database.query_all(
        f"SELECT {_MED_COLUMNS} FROM medications WHERE client_id = ?{clause} "
        "ORDER BY due_minute, name",
        (client_id,),
    )
    return [med_to_record(row) for row in rows]


def active_on(database: Database, day_on: date) -> list[Medication]:
    """Every prescription in force on a day, across all clients.

    A stopped prescription is still in force on the days before its end date,
    so this is a question about dates rather than about status.
    """
    rows = database.query_all(
        f"SELECT {_MED_COLUMNS} FROM medications "
        "WHERE starts_on <= ? AND (ends_on IS NULL OR ends_on >= ?) "
        "ORDER BY due_minute, client_id",
        (store_day(day_on), store_day(day_on)),
    )
    return [med_to_record(row) for row in rows]


def in_force_between(database: Database, *, start: date, end: date) -> list[Medication]:
    """Every prescription that overlaps a period, stopped ones included."""
    rows = database.query_all(
        f"SELECT {_MED_COLUMNS} FROM medications "
        "WHERE starts_on <= ? AND (ends_on IS NULL OR ends_on >= ?) "
        "ORDER BY client_id, due_minute, name",
        (store_day(end), store_day(start)),
    )
    return [med_to_record(row) for row in rows]


def insert_event(database: Database, event: MedicationEvent) -> None:
    insert_row(
        database,
        "medication_events",
        _EVENT_COLUMNS,
        (
            event.id,
            event.medication_id,
            event.client_id,
            event.visit_id,
            store_day(event.due_on),
            str(event.outcome),
            event.note,
            store_instant(event.recorded_at),
            event.recorded_by,
        ),
    )


def event_for(database: Database, medication_id: str, day_on: date) -> MedicationEvent | None:
    row = database.query_one(
        f"SELECT {_EVENT_COLUMNS} FROM medication_events WHERE medication_id = ? AND due_on = ?",
        (medication_id, store_day(day_on)),
    )
    return None if row is None else event_to_record(row)


def events_on(database: Database, day_on: date) -> list[MedicationEvent]:
    rows = database.query_all(
        f"SELECT {_EVENT_COLUMNS} FROM medication_events WHERE due_on = ? ORDER BY medication_id",
        (store_day(day_on),),
    )
    return [event_to_record(row) for row in rows]


def events_between(database: Database, *, start: date, end: date) -> list[MedicationEvent]:
    rows = database.query_all(
        f"SELECT {_EVENT_COLUMNS} FROM medication_events WHERE due_on BETWEEN ? AND ? "
        "ORDER BY due_on, medication_id",
        (store_day(start), store_day(end)),
    )
    return [event_to_record(row) for row in rows]


def events_without_visit(database: Database, *, start: date, end: date) -> list[Row]:
    """Every dose recorded in a window that is not tied to a visit.

    A dose is given during a visit, and the visit is who was there, when, and what the carer saw. A
    dose recorded with no visit behind it says medicine was given and gives nobody to ask about it:
    the record cannot be checked against the rota, and the visit it happened in cannot be found.
    """
    return database.query_all(
        "SELECT e.id AS event_id, e.client_id AS client, m.name AS medicine, "
        "e.due_on AS due_on, e.outcome AS outcome, e.recorded_by AS recorded_by "
        "FROM medication_events e JOIN medications m ON m.id = e.medication_id "
        "WHERE e.due_on BETWEEN ? AND ? AND e.visit_id IS NULL "
        "ORDER BY e.due_on, m.name",
        (store_day(start), store_day(end)),
    )


def refusals(database: Database, *, start: date, end: date) -> list[Row]:
    """Every refused dose in a window, with the medicine and the client it belongs to."""
    return database.query_all(
        "SELECT e.id AS event_id, e.client_id AS client, e.medication_id AS medication, "
        "m.name AS medicine, e.due_on AS due_on, e.note AS note, "
        "(SELECT count(*) FROM medication_events later WHERE later.medication_id = e.medication_id "
        "AND later.due_on > e.due_on AND later.outcome = 'given') AS given_after "
        "FROM medication_events e JOIN medications m ON m.id = e.medication_id "
        "WHERE e.due_on BETWEEN ? AND ? AND e.outcome = 'refused' "
        "ORDER BY e.due_on, m.name",
        (store_day(start), store_day(end)),
    )


def stopped_before_it_started(database: Database) -> list[Row]:
    """Every medicine whose course ends on a day before the day it starts.

    A medicine runs from the day it is prescribed to the day the course ends. One that stops
    before it starts covers no days at all, so the round report never asks for it, the gap report
    never sees it missing, and the record still reads as a medicine the client is on.
    """
    return database.query_all(
        "SELECT id AS medication_id, client_id AS client, name AS name, starts_on AS starts_on, "
        "ends_on AS ends_on, status AS status FROM medications "
        "WHERE ends_on IS NOT NULL AND ends_on < starts_on ORDER BY starts_on, name",
    )


def events_before_the_medicine_started(database: Database, *, start: date, end: date) -> list[Row]:
    """Every medication event due in a window on a day before the medicine was prescribed to start.

    A medicine runs from the day it starts. An event dated before that is a round recorded for a
    medicine the client was not on yet: the round sheet asks a carer to give something that is not
    due, and the medicine report counts a dose nobody prescribed.
    """
    return database.query_all(
        "SELECT e.id AS event_id, e.medication_id AS medication_id, m.name AS name, "
        "c.reference AS client_reference, e.due_on AS due_on, m.starts_on AS starts_on "
        "FROM medication_events e JOIN medications m ON m.id = e.medication_id "
        "JOIN clients c ON c.id = e.client_id "
        "WHERE e.due_on BETWEEN ? AND ? AND e.due_on < m.starts_on "
        "ORDER BY e.due_on, c.reference",
        (store_day(start), store_day(end)),
    )


def events_after_the_medicine_ended(database: Database, *, start: date, end: date) -> list[Row]:
    """Every medication event due in a window after the medicine was stopped by its end day.

    A medicine runs until the day it ends. A round dated after that asks a carer to give something
    the prescriber has already stopped, and the medicine report counts a dose that should never have
    been on the sheet.
    """
    return database.query_all(
        "SELECT e.id AS event_id, e.medication_id AS medication_id, m.name AS name, "
        "c.reference AS client_reference, e.due_on AS due_on, m.ends_on AS ends_on "
        "FROM medication_events e JOIN medications m ON m.id = e.medication_id "
        "JOIN clients c ON c.id = e.client_id "
        "WHERE e.due_on BETWEEN ? AND ? AND m.ends_on IS NOT NULL AND e.due_on > m.ends_on "
        "ORDER BY e.due_on, c.reference",
        (store_day(start), store_day(end)),
    )
