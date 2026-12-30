"""Reading and writing the supervision record."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.specs.enums import SupervisionKind
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, owned_rows, rows_between

_COLUMNS = "id, carer_id, kind, held_on, supervisor, notes, next_due_on, created_at, created_by"


def to_record(row: RowLike) -> Supervision:
    return Supervision(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        kind=SupervisionKind.parse(str(row["kind"]), field="supervision.kind"),
        held_on=day(row["held_on"], column="held_on"),
        supervisor=str(row["supervisor"]),
        notes=str(row["notes"]),
        next_due_on=day(row["next_due_on"], column="next_due_on"),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, supervision: Supervision) -> None:
    insert_row(
        database,
        "supervisions",
        _COLUMNS,
        (
            supervision.id,
            supervision.carer_id,
            str(supervision.kind),
            store_day(supervision.held_on),
            supervision.supervisor,
            supervision.notes,
            store_day(supervision.next_due_on),
            store_instant(supervision.created_at),
            supervision.created_by,
        ),
    )


def for_carer(database: Database, carer_id: str) -> list[Supervision]:
    """Every supervision on one carer, newest held first."""
    return owned_rows(
        database,
        table="supervisions",
        columns=_COLUMNS,
        owner_column="carer_id",
        owner_id=carer_id,
        order_by="held_on DESC, kind",
        convert=to_record,
    )


def latest_per_kind(database: Database, carer_id: str) -> dict[SupervisionKind, Supervision]:
    """The most recent supervision of each kind for one carer."""
    latest: dict[SupervisionKind, Supervision] = {}
    for supervision in for_carer(database, carer_id):
        latest.setdefault(supervision.kind, supervision)
    return latest


def between(database: Database, *, start: date, end: date) -> list[Supervision]:
    """Supervisions held in a window, for the pack."""
    return rows_between(
        database,
        table="supervisions",
        columns=_COLUMNS,
        column="held_on",
        start=store_day(start),
        end=store_day(end),
        order_by="held_on, carer_id",
        convert=to_record,
    )


def same_day_twice(database: Database, *, start: date, end: date) -> list[Row]:
    """Every carer-day in a window with more than one supervision on it.

    A carer is supervised once a session at a time. Two on one day is either the same conversation
    keyed twice or a second session that was never meant to count: the coverage report shows the
    carer as seen twice as often as they were, and the next one falls due early.
    """
    return database.query_all(
        "SELECT carer_id AS carer, held_on AS held_on, count(*) AS sessions, "
        "group_concat(kind, ' ') AS kinds, group_concat(supervisor, ' / ') AS supervisors "
        "FROM supervisions WHERE held_on BETWEEN ? AND ? "
        "GROUP BY carer_id, held_on HAVING count(*) > 1 ORDER BY held_on, carer_id",
        (start.isoformat(), end.isoformat()),
    )


def next_due_before_it_was_held(database: Database, *, start: date, end: date) -> list[Row]:
    """Every supervision in a window whose next session is due before the one recorded.

    A supervision sets the day the next one falls due. A record that asks for the next session
    before the one it belongs to has happened is a keying slip: the carer shows as overdue the day
    the session is logged, and the interval report reads a gap that never existed.
    """
    return database.query_all(
        "SELECT id AS supervision_id, carer_id AS carer, kind AS kind, held_on AS held_on, "
        "next_due_on AS next_due_on FROM supervisions "
        "WHERE held_on BETWEEN ? AND ? AND next_due_on < held_on "
        "ORDER BY held_on, id",
        (start.isoformat(), end.isoformat()),
    )
