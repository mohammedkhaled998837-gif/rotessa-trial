"""Rate schedules: what a minute is worth on a given day.

Both sides of the agency have one. A funder agrees what it pays per hour; a
carer agrees what they earn per hour. Both are renegotiated mid-contract, and in
both cases the day a new rate starts decides which work it prices.

So there is one schedule implementation here and two descriptions of it. A
schedule says which table it lives in, which column names the owner and the
rate, and how to turn a row into a record. Nothing else about the two differs,
which is exactly why they are not two modules.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from sqlite3 import Row
from typing import TypeVar

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.records import CarerRate, FunderRate
from rotessa.store.rows import RowLike
from rotessa.store.sql import insert_row, records

_RateT = TypeVar("_RateT", FunderRate, CarerRate)


@dataclass(frozen=True, slots=True)
class Schedule:
    """One dated rate table: where it lives and what its columns are called."""

    table: str
    owner_column: str
    rate_column: str
    columns: str
    subject: str


FUNDER_SCHEDULE = Schedule(
    table="funder_rates",
    owner_column="funder_id",
    rate_column="hourly_rate_cents",
    columns="id, funder_id, effective_from, hourly_rate_cents, note, created_at, created_by",
    subject="funder",
)

CARER_SCHEDULE = Schedule(
    table="carer_rates",
    owner_column="carer_id",
    rate_column="pay_rate_cents",
    columns="id, carer_id, effective_from, pay_rate_cents, note, created_at, created_by",
    subject="carer",
)


def funder_rate(row: RowLike) -> FunderRate:
    return FunderRate(
        id=str(row["id"]),
        funder_id=str(row["funder_id"]),
        effective_from=coerce.day(row["effective_from"], column="effective_from"),
        hourly_rate_cents=int(row["hourly_rate_cents"]),
        note=str(row["note"]),
        created_at=coerce.instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def carer_rate(row: RowLike) -> CarerRate:
    return CarerRate(
        id=str(row["id"]),
        carer_id=str(row["carer_id"]),
        effective_from=coerce.day(row["effective_from"], column="effective_from"),
        pay_rate_cents=int(row["pay_rate_cents"]),
        note=str(row["note"]),
        created_at=coerce.instant(row["created_at"], column="created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, schedule: Schedule, values: tuple[object, ...]) -> None:
    with database.transaction():
        _check_periods(database, schedule, str(values[1]), str(values[2]))
        insert_row(database, schedule.table, schedule.columns, values)


def _check_periods(database: Database, schedule: Schedule, owner_id: str, start: str) -> None:
    """A rate applies until the next scheduled start. Protect withdrawn runs as well."""
    if schedule == FUNDER_SCHEDULE:
        table, label, reference = "invoices", "invoice", "number"
    else:
        table, label, reference = "pay_lines", "pay run", "period_start || '..' || period_end"
    row = database.query_one(
        f"""WITH boundary AS (
                SELECT min(effective_from) AS next_day FROM {schedule.table}
                WHERE {schedule.owner_column} = ? AND effective_from > ?
            )
            SELECT {reference} AS ref FROM {table}, boundary
            WHERE {schedule.owner_column} = ? AND period_end >= ?
            AND (next_day IS NULL OR period_start < next_day)
            ORDER BY period_start, id LIMIT 1""",
        (owner_id, start, owner_id, start),
    )
    if row is not None:
        raise InputError(
            f"the rate would change work covered by {label} {row['ref']}",
            hint="choose a start day outside already billed or run periods",
            context={"effective_from": start},
        )


def schedule_for(
    database: Database,
    schedule: Schedule,
    owner_id: str,
    convert: Callable[[Row], _RateT],
) -> list[_RateT]:
    """Every scheduled rate for one owner, oldest first."""
    rows = database.query_all(
        f"SELECT {schedule.columns} FROM {schedule.table} "
        f"WHERE {schedule.owner_column} = ? ORDER BY effective_from, id",
        (owner_id,),
    )
    return records(rows, convert)


def rate_on(
    database: Database, schedule: Schedule, owner_id: str, on: date, *, fallback_cents: int
) -> int:
    """The rate in force on one day, in cents.

    The fallback is the owner's own rate: it applies before the first scheduled
    change, and keeps an owner with no schedule priced exactly as before.
    """
    row = database.query_one(
        f"SELECT {schedule.rate_column} FROM {schedule.table} "
        f"WHERE {schedule.owner_column} = ? AND effective_from <= ? "
        "ORDER BY effective_from DESC LIMIT 1",
        (owner_id, coerce.store_day(on)),
    )
    return fallback_cents if row is None else int(row[schedule.rate_column])


def last_change_by(database: Database, schedule: Schedule) -> dict[str, date]:
    """The day each owner's rate last changed, for the owners that have a schedule.

    An owner missing from the answer has never had its rate changed: the rate it was set up
    with is the only one it has had, so the schedule cannot say how long it has stood.
    """
    rows = database.query_all(
        f"SELECT {schedule.owner_column} AS owner, MAX(effective_from) AS last_on "
        f"FROM {schedule.table} GROUP BY {schedule.owner_column}",
        (),
    )
    return {
        str(row["owner"]): coerce.day(
            str(row["last_on"]), column=f"{schedule.table}.effective_from"
        )
        for row in rows
    }


def changes_between(
    database: Database, schedule: Schedule, *, start: date, end: date
) -> list[tuple[str, date, int]]:
    """Every rate that starts in a window, as (owner, first day, rate).

    A rate is dated, so a change is a row rather than an edit: the rows that start inside the
    window are the changes somebody made in it.
    """
    rows = database.query_all(
        f"SELECT {schedule.owner_column} AS owner, effective_from, {schedule.rate_column} AS rate "
        f"FROM {schedule.table} WHERE effective_from BETWEEN ? AND ? "
        "ORDER BY effective_from, owner",
        (start.isoformat(), end.isoformat()),
    )
    return [
        (
            str(row["owner"]),
            coerce.day(str(row["effective_from"]), column=f"{schedule.table}.effective_from"),
            int(str(row["rate"])),
        )
        for row in rows
    ]


def refuse_duplicate(database: Database, schedule: Schedule, owner_id: str, on: date) -> None:
    """A second rate for the same first day is a mistake, not a change."""
    row = database.query_one(
        f"SELECT id FROM {schedule.table} WHERE {schedule.owner_column} = ? AND effective_from = ?",
        (owner_id, coerce.store_day(on)),
    )
    if row is not None:
        raise InputError(
            f"that {schedule.subject} already has a rate starting on that day",
            hint="a rate change starts on a new day; leave the old day alone",
            context={"effective_from": on.isoformat()},
        )
