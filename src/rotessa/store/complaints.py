"""Reading and writing the complaint record."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import ComplaintState
from rotessa.store.coerce import day, instant, maybe_day, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Complaint
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, records

_COLUMNS = (
    "id, reference, client_id, raised_by, received_on, summary, acknowledged_on, "
    "responded_on, closed_on, outcome, state, created_at, created_by"
)


def to_record(row: RowLike) -> Complaint:
    client_id = row["client_id"]
    return Complaint(
        id=str(row["id"]),
        reference=str(row["reference"]),
        client_id=None if client_id is None else str(client_id),
        raised_by=str(row["raised_by"]),
        received_on=day(row["received_on"], column="received_on"),
        summary=str(row["summary"]),
        acknowledged_on=maybe_day(row["acknowledged_on"], column="acknowledged_on"),
        responded_on=maybe_day(row["responded_on"], column="responded_on"),
        closed_on=maybe_day(row["closed_on"], column="closed_on"),
        outcome=str(row["outcome"]),
        state=ComplaintState.parse(str(row["state"]), field="complaint.state"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, complaint: Complaint) -> None:
    insert_row(
        database,
        "complaints",
        _COLUMNS,
        (
            complaint.id,
            complaint.reference,
            complaint.client_id,
            complaint.raised_by,
            store_day(complaint.received_on),
            complaint.summary,
            store_day(complaint.acknowledged_on),
            store_day(complaint.responded_on),
            store_day(complaint.closed_on),
            complaint.outcome,
            str(complaint.state),
            store_instant(complaint.created_at),
            complaint.created_by,
        ),
    )


def get(database: Database, complaint_id: str) -> Complaint:
    from rotessa.errors import NotFoundError

    row = database.query_one(f"SELECT {_COLUMNS} FROM complaints WHERE id = ?", (complaint_id,))
    if row is None:
        raise NotFoundError("no such complaint", context={"complaint_id": complaint_id})
    return to_record(row)


def find(database: Database, reference: str) -> Complaint | None:
    row = database.query_one(
        f"SELECT {_COLUMNS} FROM complaints WHERE reference = ?", (reference.strip().upper(),)
    )
    return None if row is None else to_record(row)


def between(database: Database, *, start: date, end: date) -> list[Complaint]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM complaints WHERE received_on >= ? AND received_on <= ? "
        "ORDER BY received_on, reference",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)


def open_complaints(database: Database) -> list[Complaint]:
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM complaints WHERE state <> ? ORDER BY received_on, reference",
        (str(ComplaintState.CLOSED),),
    )
    return records(rows, to_record)


def save(database: Database, complaint: Complaint) -> None:
    database.execute(
        "UPDATE complaints SET acknowledged_on = ?, responded_on = ?, closed_on = ?, "
        "outcome = ?, state = ? WHERE id = ?",
        (
            store_day(complaint.acknowledged_on),
            store_day(complaint.responded_on),
            store_day(complaint.closed_on),
            complaint.outcome,
            str(complaint.state),
            complaint.id,
        ),
    )


def out_of_order(database: Database, *, start: date, end: date) -> list[Row]:
    """Every complaint in a window whose own dates run backwards.

    A complaint is acknowledged, then answered, then closed, in that order. A record whose answer
    comes before its acknowledgement, or whose closure comes before its answer, is a set of dates
    keyed in the wrong boxes: the response-time report reads a negative number and the
    acknowledgement it counts was never sent.
    """
    return database.query_all(
        "SELECT reference AS reference, client_id AS client, received_on AS received_on, "
        "acknowledged_on AS acknowledged_on, responded_on AS responded_on, closed_on AS closed_on "
        "FROM complaints WHERE received_on BETWEEN ? AND ? AND ("
        "(acknowledged_on IS NOT NULL AND responded_on IS NOT NULL "
        "AND responded_on < acknowledged_on) OR "
        "(responded_on IS NOT NULL AND closed_on IS NOT NULL AND closed_on < responded_on) OR "
        "(acknowledged_on IS NOT NULL AND acknowledged_on < received_on)) "
        "ORDER BY received_on, reference",
        (store_day(start), store_day(end)),
    )


def closed_without_a_date(database: Database, *, start: date, end: date) -> list[Row]:
    """Every complaint received in a window that is closed with no day it was closed on.

    Closing a complaint is the moment the clock stops: the response time, the report to the funder
    and the pattern of repeat complaints are all counted from the day it closed. A closed complaint
    with no such day cannot be counted, so the file reads as handled while nothing dates it.
    """
    return database.query_all(
        "SELECT id AS complaint_id, reference AS reference, client_id AS client, "
        "received_on AS received_on, state AS state "
        "FROM complaints WHERE received_on BETWEEN ? AND ? AND state = 'closed' "
        "AND closed_on IS NULL ORDER BY received_on, reference",
        (store_day(start), store_day(end)),
    )


def acknowledged_after_close(database: Database, *, start: date, end: date) -> list[Row]:
    """Every complaint in a window acknowledged on a day after the day it was closed.

    A complaint is acknowledged when the agency first answers the person who raised it. One
    acknowledged after it was closed says the file was finished before anybody replied, and the
    response-time report counts a reply that came after the case was already shut.
    """
    return database.query_all(
        "SELECT id AS complaint_id, reference AS reference, client_id AS client, "
        "received_on AS received_on, acknowledged_on AS acknowledged_on, closed_on AS closed_on "
        "FROM complaints WHERE received_on BETWEEN ? AND ? "
        "AND acknowledged_on IS NOT NULL AND closed_on IS NOT NULL "
        "AND acknowledged_on > closed_on "
        "ORDER BY received_on, reference",
        (store_day(start), store_day(end)),
    )
