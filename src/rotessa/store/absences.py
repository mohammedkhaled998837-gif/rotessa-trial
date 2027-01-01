"""Reading and writing the absence record."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import AbsenceKind
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Absence
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, rows_overlapping

_COLUMNS = (
    "id, carer_id, kind, starts_on, ends_on, reason, return_to_work_on, "
    "interviewed_by, interview_notes, created_at, created_by"
)


def to_record(row: RowLike) -> Absence:
    return Absence(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        kind=AbsenceKind.parse(str(row["kind"]), field="absence.kind"),
        starts_on=day(row["starts_on"], column="starts_on"),
        ends_on=None if row["ends_on"] is None else day(row["ends_on"], column="ends_on"),
        reason=str(row["reason"]),
        return_to_work_on=(
            None
            if row["return_to_work_on"] is None
            else day(row["return_to_work_on"], column="return_to_work_on")
        ),
        interviewed_by=str(row["interviewed_by"]),
        interview_notes=str(row["interview_notes"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, absence: Absence) -> None:
    insert_row(
        database,
        "absences",
        _COLUMNS,
        (
            absence.id,
            absence.carer_id,
            str(absence.kind),
            store_day(absence.starts_on),
            None if absence.ends_on is None else store_day(absence.ends_on),
            absence.reason,
            None if absence.return_to_work_on is None else store_day(absence.return_to_work_on),
            absence.interviewed_by,
            absence.interview_notes,
            store_instant(absence.created_at),
            absence.created_by,
        ),
    )


def for_carer(database: Database, carer_id: str) -> list[Absence]:
    """Every absence on one carer, newest start first."""
    return owned_rows(
        database,
        table="absences",
        columns=_COLUMNS,
        owner_column="carer_id",
        owner_id=carer_id,
        order_by="starts_on DESC",
        convert=to_record,
    )


def update(database: Database, absence: Absence) -> None:
    """Close an absence, or record the interview on one already closed."""
    database.execute(
        "UPDATE absences SET ends_on = ?, return_to_work_on = ?, interviewed_by = ?, "
        "interview_notes = ? WHERE id = ?",
        (
            None if absence.ends_on is None else store_day(absence.ends_on),
            None if absence.return_to_work_on is None else store_day(absence.return_to_work_on),
            absence.interviewed_by,
            absence.interview_notes,
            absence.id,
        ),
    )


def get(database: Database, absence_id: str) -> Absence | None:
    row = database.query_one(f"SELECT {_COLUMNS} FROM absences WHERE id = ?", (absence_id,))
    return None if row is None else to_record(row)


def between(database: Database, *, start: date, end: date) -> list[Absence]:
    """Absences that overlap a window, for the pack."""
    return rows_overlapping(
        database,
        table="absences",
        columns=_COLUMNS,
        start_column="starts_on",
        end_column="ends_on",
        start=store_day(start),
        end=store_day(end),
        order_by="starts_on, carer_id",
        convert=to_record,
    )


def overlapping(database: Database) -> list[Row]:
    """Every pair of absences for one carer whose days overlap.

    A carer is away once at a time. Two spells that overlap are a record keyed twice, or an open
    spell nobody closed before the next one started: the absence rate counts the days twice, and the
    return to work interview is due against the wrong one.
    """
    return database.query_all(
        "SELECT c.reference AS carer_reference, a.kind AS first_kind, a.starts_on AS first_start, "
        "coalesce(a.ends_on, '9999-12-31') AS first_end, b.kind AS second_kind, "
        "b.starts_on AS second_start, coalesce(b.ends_on, '9999-12-31') AS second_end "
        "FROM absences a JOIN absences b ON b.carer_id = a.carer_id AND b.id > a.id "
        "JOIN carers c ON c.id = a.carer_id "
        "WHERE a.starts_on <= coalesce(b.ends_on, '9999-12-31') "
        "AND b.starts_on <= coalesce(a.ends_on, '9999-12-31') "
        "ORDER BY a.carer_id, a.starts_on, b.starts_on",
    )


def ends_before_it_starts(database: Database, *, start: date, end: date) -> list[Row]:
    """Every absence in a window that ends on a day before the day it starts.

    A spell off runs from the first day to the last. One that ends before it starts is a keying
    slip: the days it covers come out negative, the absence rate divides by a number that cannot be,
    and the rota refuses bookings on days the carer was never away.
    """
    return database.query_all(
        "SELECT id AS absence_id, carer_id AS carer, kind AS kind, starts_on AS starts_on, "
        "ends_on AS ends_on FROM absences "
        "WHERE starts_on BETWEEN ? AND ? AND ends_on IS NOT NULL AND ends_on < starts_on "
        "ORDER BY starts_on, id",
        (start.isoformat(), end.isoformat()),
    )


def spells_with_carers(database: Database, *, start: date, end: date) -> list[Row]:
    """Dates and carer details for every spell touching the window."""
    return database.query_all(
        "SELECT c.reference, c.name, a.starts_on, a.ends_on "
        "FROM absences a JOIN carers c ON a.carer_id = c.id "
        "WHERE a.starts_on <= ? AND (a.ends_on IS NULL OR a.ends_on >= ?)",
        (end.isoformat(), start.isoformat()),
    )
