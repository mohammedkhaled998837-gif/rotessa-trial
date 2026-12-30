"""Reading and writing the periods a client's care is paused."""

from __future__ import annotations

from datetime import date

from rotessa.store import stranded as stranded_store
from rotessa.store.coerce import day, instant, store_day, store_instant
from rotessa.store.database import Database
from rotessa.store.records import ClientPause
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, records

_COLUMNS = "id, client_id, starts_on, ends_on, reason, created_at, created_by"


def to_record(row: RowLike) -> ClientPause:
    return ClientPause(
        id=str(row["id"]),
        client_id=str(row["client_id"]),
        starts_on=day(row["starts_on"], column="starts_on"),
        ends_on=day(row["ends_on"], column="ends_on"),
        reason=str(row["reason"]),
        created_at=instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(
    database: Database,
    pause: ClientPause,
    *,
    release: bool = False,
    updated_at: str = "",
    message: str = "that client already has {count} visit(s) booked in the pause",
    hint: str = "release the visits back to the unassigned pool, or pause different days",
) -> tuple[str, ...]:
    """Record a pause, refusing one that leaves booked visits inside it.

    Care that is suspended and still booked is worse than care that is not booked: the rota reads as
    covered and nobody goes looking. The refusal lives here so every path that pauses a client
    inherits it, the way booking leave refuses for a carer.
    """
    released = stranded_store.guard(
        database,
        start=pause.starts_on,
        end=pause.ends_on,
        client_id=pause.client_id,
        release=release,
        updated_at=updated_at,
        message=message,
        hint=hint,
        context={
            "client_id": pause.client_id,
            "from": pause.starts_on.isoformat(),
            "to": pause.ends_on.isoformat(),
        },
    )
    insert_row(
        database,
        "client_pauses",
        _COLUMNS,
        (
            pause.id,
            pause.client_id,
            store_day(pause.starts_on),
            store_day(pause.ends_on),
            pause.reason,
            store_instant(pause.created_at),
            pause.created_by,
        ),
    )
    return released


def for_client(database: Database, client_id: str) -> list[ClientPause]:
    """Every pause on one client, oldest first."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM client_pauses WHERE client_id = ? ORDER BY starts_on, id",
        (client_id,),
    )
    return records(rows, to_record)


def overlapping(database: Database, *, client_id: str, start: date, end: date) -> list[ClientPause]:
    """Pauses that touch a window, which is how the rota asks the question."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM client_pauses WHERE client_id = ? "
        "AND starts_on <= ? AND ends_on >= ? ORDER BY starts_on",
        (client_id, store_day(end), store_day(start)),
    )
    return records(rows, to_record)


def spanning_between(database: Database, *, start: date, end: date) -> list[ClientPause]:
    """Pauses that touch a window, including the ones that began before it and run into it.

    A pause that started last month still suspended care this month, so a report about the days
    inside the window needs the stretches that straddle its edges as well as the ones inside it.
    """
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM client_pauses WHERE starts_on <= ? AND ends_on >= ? "
        "ORDER BY starts_on, client_id",
        (store_day(end), store_day(start)),
    )
    return records(rows, to_record)


def between(database: Database, *, start: date, end: date) -> list[ClientPause]:
    """Pauses that begin in a window, for the pack."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM client_pauses WHERE starts_on >= ? AND starts_on <= ? "
        "ORDER BY starts_on, client_id",
        (store_day(start), store_day(end)),
    )
    return records(rows, to_record)
