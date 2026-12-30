"""Notice served on a funder contract.

A notice is one row: the day it was served, the notice period the contract carried that day, and
the day the contract therefore ends. The end day is stored rather than recomputed, so
renegotiating the notice period afterwards cannot move a contract that is already ending.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from sqlite3 import Row

from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.rows import RowLike

_COLUMNS = (
    "id, funder_id, served_on, notice_days, ends_on, note, created_at, created_by, "
    "withdrawn_on, withdrawn_by"
)


@dataclass(frozen=True, slots=True)
class FunderNotice:
    """One notice served on one contract."""

    id: str
    funder_id: str
    served_on: date
    notice_days: int
    ends_on: date
    note: str
    created_at: datetime
    created_by: str
    withdrawn_on: date | None = None
    withdrawn_by: str | None = None

    @property
    def withdrawn(self) -> bool:
        return self.withdrawn_on is not None


def to_record(row: RowLike) -> FunderNotice:
    return FunderNotice(
        id=str(row["id"]),
        funder_id=str(row["funder_id"]),
        served_on=coerce.day(str(row["served_on"]), column="funder_notices.served_on"),
        notice_days=int(row["notice_days"]),
        ends_on=coerce.day(str(row["ends_on"]), column="funder_notices.ends_on"),
        note=str(row["note"]),
        created_at=coerce.instant(row["created_at"], column="funder_notices.created_at"),
        created_by=str(row["created_by"]),
        withdrawn_on=(
            None
            if row["withdrawn_on"] is None
            else coerce.day(str(row["withdrawn_on"]), column="funder_notices.withdrawn_on")
        ),
        withdrawn_by=None if row["withdrawn_by"] is None else str(row["withdrawn_by"]),
    )


def insert(database: Database, notice: FunderNotice) -> None:
    """Write one notice."""
    database.execute(
        "INSERT INTO funder_notices (id, funder_id, served_on, notice_days, ends_on, note, "
        "created_at, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            notice.id,
            notice.funder_id,
            coerce.store_day(notice.served_on),
            notice.notice_days,
            coerce.store_day(notice.ends_on),
            notice.note,
            coerce.store_instant(notice.created_at),
            notice.created_by,
        ),
    )


def for_funder(database: Database, funder_id: str) -> list[FunderNotice]:
    """Every notice served on one contract, oldest first, withdrawn ones included."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM funder_notices WHERE funder_id = ? ORDER BY served_on, id",
        (funder_id,),
    )
    return [to_record(row) for row in rows]


def latest(database: Database, funder_id: str) -> FunderNotice | None:
    """The most recent notice still standing on a contract, or nothing if there is none.

    A withdrawn notice is history: it is listed by ``for_funder`` and skipped here, because every
    caller of this function is asking what the contract is working to now.
    """
    row = database.query_one(
        f"SELECT {_COLUMNS} FROM funder_notices WHERE funder_id = ? AND withdrawn_on IS NULL "
        "ORDER BY served_on DESC LIMIT 1",
        (funder_id,),
    )
    return None if row is None else to_record(row)


def ending_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Every notice whose end day falls in a window, with the contract it belongs to."""
    return database.query_all(
        "SELECT f.reference AS funder, f.name AS funder_name, n.served_on AS served_on, "
        "n.notice_days AS notice_days, n.ends_on AS ends_on "
        "FROM funder_notices n JOIN funders f ON f.id = n.funder_id "
        "WHERE n.ends_on BETWEEN ? AND ? AND n.withdrawn_on IS NULL "
        "ORDER BY n.ends_on, f.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def running_on(database: Database, *, on: date) -> dict[str, FunderNotice]:
    """The notice each contract is running under on a day, keyed by funder id."""
    rows = database.query_all(
        "SELECT n.* FROM funder_notices n "
        "JOIN (SELECT funder_id, MAX(served_on) AS latest FROM funder_notices "
        "WHERE served_on <= ? AND withdrawn_on IS NULL GROUP BY funder_id) pick "
        "ON pick.funder_id = n.funder_id AND pick.latest = n.served_on "
        "WHERE n.ends_on >= ?",
        (coerce.store_day(on), coerce.store_day(on)),
    )
    return {str(row["funder_id"]): to_record(row) for row in rows}


def visits_booked_after(database: Database, *, funder_id: str, after: date) -> int:
    """How many visits are still booked for a contract's clients beyond a day."""
    row = database.query_one(
        "SELECT COUNT(*) AS booked FROM visits v JOIN clients c ON c.id = v.client_id "
        "WHERE c.funder_id = ? AND v.visit_date > ?",
        (funder_id, coerce.store_day(after)),
    )
    return 0 if row is None else int(row["booked"] or 0)


def ends_by_funder(database: Database) -> dict[str, date]:
    """The day each contract ends, for the contracts with a notice still standing."""
    rows = database.query_all(
        "SELECT funder_id, MAX(ends_on) AS ends_on FROM funder_notices "
        "WHERE withdrawn_on IS NULL GROUP BY funder_id"
    )
    return {
        str(row["funder_id"]): coerce.day(str(row["ends_on"]), column="funder_notices.ends_on")
        for row in rows
    }


def withdraw(database: Database, *, notice_id: str, on: date, actor: str) -> None:
    """Mark a notice withdrawn, keeping the row and who withdrew it."""
    database.execute(
        "UPDATE funder_notices SET withdrawn_on = ?, withdrawn_by = ? WHERE id = ?",
        (coerce.store_day(on), actor, notice_id),
    )
