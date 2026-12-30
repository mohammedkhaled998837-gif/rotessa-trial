"""Reading and writing the incident record."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.errors import NotFoundError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity, IncidentState
from rotessa.store.coerce import day, instant, maybe_day, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Incident, IncidentAction
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, records

_COLUMNS = (
    "id, client_id, visit_id, occurred_on, category, severity, summary, action_taken, "
    "reported_by, created_at, state, closed_on, closed_by"
)


def to_record(row: RowLike) -> Incident:
    visit_id = row["visit_id"]
    return Incident(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        visit_id=None if visit_id is None else str(visit_id),
        occurred_on=day(row["occurred_on"], column="occurred_on"),
        category=IncidentCategory(str(row["category"])),
        severity=IncidentSeverity(str(row["severity"])),
        summary=str(row["summary"]),
        action_taken=str(row["action_taken"]),
        reported_by=str(row["reported_by"]),
        created_at=instant(row["created_at"], column="created_at"),
        state=IncidentState.parse(str(row["state"]), field="incident.state"),
        closed_on=maybe_day(row["closed_on"], column="closed_on"),
        closed_by=None if row["closed_by"] is None else str(row["closed_by"]),
    )


def insert(database: Database, incident: Incident) -> None:
    insert_row(
        database,
        "incidents",
        _COLUMNS,
        (
            incident.id,
            incident.client_id,
            incident.visit_id,
            store_day(incident.occurred_on),
            str(incident.category),
            str(incident.severity),
            incident.summary,
            incident.action_taken,
            incident.reported_by,
            store_instant(incident.created_at),
            str(incident.state),
            store_day(incident.closed_on),
            incident.closed_by,
        ),
    )


def get(database: Database, incident_id: str) -> Incident:
    row = database.query_one(f"SELECT {_COLUMNS} FROM incidents WHERE id = ?", (incident_id,))
    if row is None:
        raise NotFoundError("no such incident", context={"incident_id": incident_id})
    return to_record(row)


def for_client(database: Database, client_id: str) -> list[Incident]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM incidents WHERE client_id = ? ORDER BY occurred_on DESC, id",
        (client_id,),
    )
    return records(rows, to_record)


def between(database: Database, *, start: date, end: date) -> list[Incident]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM incidents WHERE occurred_on BETWEEN ? AND ? "
        "ORDER BY occurred_on, id",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)


_ACTION_COLUMNS = (
    "id, incident_id, description, owner, due_on, done_on, done_by, created_at, created_by"
)


def action_to_record(row: RowLike) -> IncidentAction:
    return IncidentAction(
        id=str(row["id"]),
        incident_id=str(row["incident_id"]),
        description=str(row["description"]),
        owner=str(row["owner"]),
        due_on=day(row["due_on"], column="due_on"),
        done_on=maybe_day(row["done_on"], column="done_on"),
        done_by=None if row["done_by"] is None else str(row["done_by"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert_action(database: Database, action: IncidentAction) -> None:
    insert_row(
        database,
        "incident_actions",
        _ACTION_COLUMNS,
        (
            action.id,
            action.incident_id,
            action.description,
            action.owner,
            store_day(action.due_on),
            store_day(action.done_on),
            action.done_by,
            store_instant(action.created_at),
            action.created_by,
        ),
    )


def actions_for(database: Database, incident_id: str) -> list[IncidentAction]:
    """Every action on one incident, soonest due first."""
    return owned_rows(
        database,
        table="incident_actions",
        columns=_ACTION_COLUMNS,
        owner_column="incident_id",
        owner_id=incident_id,
        order_by="due_on, id",
        convert=action_to_record,
    )


def complete_action(database: Database, action_id: str, *, done_on: date, done_by: str) -> None:
    database.execute(
        "UPDATE incident_actions SET done_on = ?, done_by = ? WHERE id = ?",
        (store_day(done_on), done_by, action_id),
    )


def set_state(
    database: Database, incident_id: str, *, state: IncidentState, on: date, by: str
) -> None:
    database.execute(
        "UPDATE incidents SET state = ?, closed_on = ?, closed_by = ? WHERE id = ?",
        (
            str(state),
            None if state is IncidentState.OPEN else store_day(on),
            None if state is IncidentState.OPEN else by,
            incident_id,
        ),
    )


def closed_before_it_happened(database: Database, *, start: date, end: date) -> list[Row]:
    """Every incident in a window closed on a day before the day it happened.

    An incident is closed after it is dealt with, and it is dealt with after it happens. A closure
    dated before the incident is a keying slip: the response time reads as negative, the incident
    counts as closed when it is still open, and the safeguarding pack shows a case resolved before
    anybody knew about it.
    """
    return database.query_all(
        "SELECT id AS incident_id, client_id AS client, occurred_on AS occurred_on, "
        "closed_on AS closed_on, category AS category, severity AS severity, state AS state "
        "FROM incidents WHERE occurred_on BETWEEN ? AND ? AND closed_on IS NOT NULL "
        "AND closed_on < occurred_on ORDER BY occurred_on, id",
        (start.isoformat(), end.isoformat()),
    )


def closed_without_a_date(database: Database, *, start: date, end: date) -> list[Row]:
    """Every incident in a window that is closed with no day it was closed on.

    An incident is closed when the agency has done what it said it would. The day it closed is what
    the funder's notification and the follow-up review are counted from, so a closed incident with
    no such day reads as finished while nothing dates the finish.
    """
    return database.query_all(
        "SELECT id AS incident_id, client_id AS client, occurred_on AS occurred_on, "
        "severity AS severity FROM incidents WHERE occurred_on BETWEEN ? AND ? "
        "AND state = 'closed' AND closed_on IS NULL ORDER BY occurred_on, id",
        (store_day(start), store_day(end)),
    )


def actions_due_before_the_incident(database: Database, *, start: date, end: date) -> list[Row]:
    """Every incident action due in a window on a day before the incident happened.

    An action is the thing the agency said it would do about an incident, so its day comes after
    the incident. One due before it is a date keyed in the wrong box: the action reads as overdue
    or done before there was anything to act on.
    """
    return database.query_all(
        "SELECT a.id AS action_id, a.incident_id AS incident_id, c.reference AS client_reference, "
        "i.occurred_on AS occurred_on, a.due_on AS due_on, a.owner AS owner "
        "FROM incident_actions a JOIN incidents i ON i.id = a.incident_id "
        "JOIN clients c ON c.id = i.client_id "
        "WHERE a.due_on BETWEEN ? AND ? AND a.due_on < i.occurred_on "
        "ORDER BY a.due_on, c.reference",
        (store_day(start), store_day(end)),
    )


def actions_done_before_the_incident(database: Database, *, start: date, end: date) -> list[Row]:
    """Every incident action marked done in a window on a day before the incident happened.

    An action is the thing the agency did about an incident, so it cannot be done before the
    incident existed. One marked done earlier is a date keyed in the wrong box: the safeguarding
    trail shows work completed before there was anything to act on.
    """
    return database.query_all(
        "SELECT a.id AS action_id, a.incident_id AS incident_id, c.reference AS client_reference, "
        "i.occurred_on AS occurred_on, a.done_on AS done_on, a.owner AS owner "
        "FROM incident_actions a JOIN incidents i ON i.id = a.incident_id "
        "JOIN clients c ON c.id = i.client_id "
        "WHERE a.done_on BETWEEN ? AND ? AND a.done_on < i.occurred_on "
        "ORDER BY a.done_on, c.reference",
        (store_day(start), store_day(end)),
    )
