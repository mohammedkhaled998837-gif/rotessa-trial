"""Small SQL building blocks shared by the repositories.

Only two things are ever assembled into a statement: a column list taken from
a closed allowlist, and an ``IN`` list bound as one JSON parameter. Values are
always bound. An identifier that is not on an allowlist is a programming
error, and it is raised as one rather than interpolated.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from sqlite3 import Row
from typing import TypeVar

from rotessa.errors import InputError
from rotessa.store.database import Database

_RecordT = TypeVar("_RecordT")


def insert_row(database: Database, table: str, columns: str, values: Sequence[object]) -> None:
    """Insert one row, with the placeholder count derived from the columns.

    The column list and the values are the only two things a caller should have
    to get right; counting question marks by hand is where a silent column
    mismatch comes from.
    """
    names = [name.strip() for name in columns.split(",")]
    database.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({', '.join('?' * len(names))})",
        tuple(values),
    )


def filters(limit: int | None) -> tuple[list[str], list[object]]:
    """Open a filtered listing: refuse a silly limit, then start collecting clauses.

    Every paged read in the store begins the same way, so it begins here: one
    place decides that a limit below one is a mistake rather than an empty page.
    ``None`` means no page at all, which is what a report that rolls its rows up
    into a figure needs: a figure taken from a page is a figure about the page.
    """
    if limit is not None and limit < 1:
        raise InputError("limit must be at least 1", context={"limit": str(limit)})
    return [], []


def limit_clause(limit: int | None) -> str:
    """The LIMIT part of a read, or nothing when every row is wanted."""
    return "" if limit is None else " LIMIT ?"


def limit_parameters(limit: int | None) -> tuple[object, ...]:
    """The parameters that go with ``limit_clause``."""
    return () if limit is None else (limit,)


def records(rows: Sequence[Row], convert: Callable[[Row], _RecordT]) -> list[_RecordT]:
    """Turn a page of rows into records, the one way every repository does it."""
    return [convert(row) for row in rows]


def owned_rows(
    database: Database,
    *,
    table: str,
    columns: str,
    owner_column: str,
    owner_id: str,
    order_by: str,
    convert: Callable[[Row], _RecordT],
) -> list[_RecordT]:
    """Every row of one table owned by one id, in the order that table reads best.

    A register attached to a party (a clearance, a risk, a note) is read the
    same way every time: filter by the owner, order inside it, convert. The
    query is built here so the tables cannot drift apart in how they do it.
    """
    rows = database.query_all(
        f"SELECT {columns} FROM {table} WHERE {owner_column} = ? ORDER BY {order_by}",
        (owner_id,),
    )
    return records(rows, convert)


def rows_between(
    database: Database,
    *,
    table: str,
    columns: str,
    column: str,
    start: object,
    end: object,
    order_by: str,
    convert: Callable[[Row], _RecordT],
) -> list[_RecordT]:
    """Rows whose own date column falls inside a window, in reading order."""
    rows = database.query_all(
        f"SELECT {columns} FROM {table} WHERE {column} >= ? AND {column} <= ? ORDER BY {order_by}",
        (start, end),
    )
    return records(rows, convert)


def rows_overlapping(
    database: Database,
    *,
    table: str,
    columns: str,
    start_column: str,
    end_column: str,
    start: object,
    end: object,
    order_by: str,
    convert: Callable[[Row], _RecordT],
) -> list[_RecordT]:
    """Rows whose span touches a window: a stretch that started before it ended.

    An absence is a span rather than a day, so a pack for one week still has to
    carry the fortnight somebody was away. An open row has no end, so it
    overlaps everything from its start onwards.
    """
    rows = database.query_all(
        f"SELECT {columns} FROM {table} WHERE {start_column} <= ? "
        f"AND ({end_column} IS NULL OR {end_column} >= ?) ORDER BY {order_by}",
        (end, start),
    )
    return records(rows, convert)


def checked_columns(requested: Iterable[str], allowed: frozenset[str]) -> tuple[str, ...]:
    """Filter an update map down to the allowlisted columns, refusing the rest."""
    columns = tuple(requested)
    unknown = [column for column in columns if column not in allowed]
    if unknown:
        raise InputError(
            "unknown column in update",
            hint="allowed columns: " + ", ".join(sorted(allowed)),
            context={"columns": ", ".join(unknown)},
        )
    return columns


def assign_clause(columns: Sequence[str]) -> str:
    """``a = ?, b = ?`` for an already-allowlisted column list."""
    if not columns:
        raise InputError("an update needs at least one column")
    return ", ".join(f"{column} = ?" for column in columns)


def json_array(values: Iterable[str]) -> str:
    """One bound parameter standing in for an IN list, read back with json_each."""
    return json.dumps(sorted(set(values)))


def like_pattern(fragment: str) -> str:
    """Escape LIKE wildcards so a search for ``50%`` means those characters."""
    escaped = fragment.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
