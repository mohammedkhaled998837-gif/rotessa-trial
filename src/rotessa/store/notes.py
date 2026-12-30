"""Reading and writing the notes attached to visits."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.coerce import instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import VisitNote
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, records

_COLUMNS = "id, visit_id, note, recorded_at, recorded_by"


def to_record(row: RowLike) -> VisitNote:
    return VisitNote(
        id=str(row["id"]),
        visit_id=str(row["visit_id"]),
        note=str(row["note"]),
        recorded_at=instant(row["recorded_at"], column="recorded_at"),
        recorded_by=str(row["recorded_by"]),
    )


def insert(database: Database, note: VisitNote) -> None:
    insert_row(
        database,
        "visit_notes",
        _COLUMNS,
        (note.id, note.visit_id, note.note, store_instant(note.recorded_at), note.recorded_by),
    )


def for_visit(database: Database, visit_id: str) -> list[VisitNote]:
    """Every note on one visit, oldest first."""
    return owned_rows(
        database,
        table="visit_notes",
        columns=_COLUMNS,
        owner_column="visit_id",
        owner_id=visit_id,
        order_by="recorded_at, rowid",
        convert=to_record,
    )


def for_visits_between(database: Database, *, start: date, end: date) -> dict[str, list[VisitNote]]:
    """Every note written about a visit that happened in a window, keyed by the visit.

    A note is read against the visit it belongs to, so the window is the visits' own dates rather
    than the days the notes were typed.
    """
    rows = database.query_all(
        "SELECT n.id, n.visit_id, n.note, n.recorded_at, n.recorded_by "
        "FROM visit_notes n JOIN visits v ON v.id = n.visit_id "
        "WHERE v.visit_date BETWEEN ? AND ? ORDER BY n.recorded_at, n.id",
        (store_day(start), store_day(end)),
    )
    grouped: dict[str, list[VisitNote]] = {}
    for row in records(rows, to_record):
        grouped.setdefault(row.visit_id, []).append(row)
    return grouped


def between(database: Database, *, start: date, end: date) -> list[VisitNote]:
    """Notes written about visits in a window, in the order they were written."""
    rows = database.query_all(
        "SELECT n.id, n.visit_id, n.note, n.recorded_at, n.recorded_by FROM visit_notes n "
        "JOIN visits v ON v.id = n.visit_id WHERE v.visit_date >= ? AND v.visit_date <= ? "
        "ORDER BY v.visit_date, n.recorded_at, n.rowid",
        (start.isoformat(), end.isoformat()),
    )
    return records(rows, to_record)


def recorded_before_the_visit(database: Database, *, start: date, end: date) -> list[Row]:
    """Every visit note in a window written before the visit it belongs to had started.

    A note is the record of what happened on a call, so it is written after the call began. One
    written before the carer arrived is a note keyed against the wrong visit, or a record written
    from the rota rather than from the visit, and the care file then says the carer saw something
    they could not have seen yet.
    """
    return database.query_all(
        "SELECT n.id AS note_id, n.visit_id AS visit_id, c.reference AS client_reference, "
        "v.visit_date AS visit_date, n.recorded_at AS recorded_at, v.started_at AS started_at "
        "FROM visit_notes n JOIN visits v ON v.id = n.visit_id "
        "JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.started_at IS NOT NULL "
        "AND n.recorded_at < v.started_at "
        "ORDER BY v.visit_date, c.reference",
        (store_day(start), store_day(end)),
    )


def on_cancelled_visits(database: Database, *, start: date, end: date) -> list[Row]:
    """Every visit note in a window on a visit that was cancelled.

    A note is the record of a call that happened. A note on a cancelled visit says the carer was
    there on a day the rota says nobody went: the care file contradicts the rota, and either the
    cancellation was wrong or the note was keyed against the wrong visit.
    """
    return database.query_all(
        "SELECT n.id AS note_id, n.visit_id AS visit_id, c.reference AS client_reference, "
        "v.visit_date AS visit_date, n.recorded_at AS recorded_at "
        "FROM visit_notes n JOIN visits v ON v.id = n.visit_id "
        "JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ? AND ? AND v.state = 'cancelled' "
        "ORDER BY v.visit_date, c.reference",
        (store_day(start), store_day(end)),
    )
