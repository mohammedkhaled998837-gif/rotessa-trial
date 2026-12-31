"""The terms a funder contract is agreed on, and the day each set starts.

A contract is renegotiated rather than replaced, so the terms are a dated schedule
like the rates: the set in force on a day is the latest one that starts on or
before it. Reading the terms for a day is therefore one query with an order, and
nothing in the reports has to know how many times a contract has been renegotiated.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from sqlite3 import Row

from rotessa.store import coerce
from rotessa.store.database import Database
from rotessa.store.deliveries import CLOSED_VISITS
from rotessa.store.rows import RowLike

_COLUMNS = (
    "id, funder_id, effective_from, minimum_weekly_minutes, notice_days, uplift_bp, "
    "note, created_at, created_by"
)


@dataclass(frozen=True, slots=True)
class FunderTerms:
    """One dated set of contract terms."""

    id: str
    funder_id: str
    effective_from: date
    minimum_weekly_minutes: int
    notice_days: int
    uplift_bp: int
    note: str
    created_at: datetime
    created_by: str

    @property
    def minimum_weekly_hours(self) -> float:
        return self.minimum_weekly_minutes / 60


def to_record(row: RowLike) -> FunderTerms:
    return FunderTerms(
        id=str(row["id"]),
        funder_id=str(row["funder_id"]),
        effective_from=coerce.day(str(row["effective_from"]), column="funder_terms.effective_from"),
        minimum_weekly_minutes=int(row["minimum_weekly_minutes"]),
        notice_days=int(row["notice_days"]),
        uplift_bp=int(row["uplift_bp"]),
        note=str(row["note"]),
        created_at=coerce.instant(row["created_at"], column="funder_terms.created_at"),
        created_by=str(row["created_by"]),
    )


def insert(database: Database, terms: FunderTerms) -> None:
    """Write one dated set of terms."""
    database.execute(
        "INSERT INTO funder_terms (id, funder_id, effective_from, minimum_weekly_minutes, "
        "notice_days, uplift_bp, note, created_at, created_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            terms.id,
            terms.funder_id,
            coerce.store_day(terms.effective_from),
            terms.minimum_weekly_minutes,
            terms.notice_days,
            terms.uplift_bp,
            terms.note,
            coerce.store_instant(terms.created_at),
            terms.created_by,
        ),
    )


def for_funder(database: Database, funder_id: str) -> list[FunderTerms]:
    """Every set of terms for one funder, oldest first."""
    rows = database.query_all(
        f"SELECT {_COLUMNS} FROM funder_terms WHERE funder_id = ? ORDER BY effective_from, id",
        (funder_id,),
    )
    return [to_record(row) for row in rows]


def terms_on(database: Database, funder_id: str, on: date) -> FunderTerms | None:
    """The terms in force on one day, or nothing if the contract had none yet."""
    row = database.query_one(
        f"SELECT {_COLUMNS} FROM funder_terms WHERE funder_id = ? AND effective_from <= ? "
        "ORDER BY effective_from DESC LIMIT 1",
        (funder_id, coerce.store_day(on)),
    )
    return None if row is None else to_record(row)


def terms_in_force(database: Database, *, on: date) -> dict[str, FunderTerms]:
    """The terms in force on one day, keyed by funder."""
    rows = database.query_all(
        "SELECT t.* FROM funder_terms t "
        "JOIN (SELECT funder_id, MAX(effective_from) AS latest FROM funder_terms "
        "WHERE effective_from <= ? GROUP BY funder_id) pick "
        "ON pick.funder_id = t.funder_id AND pick.latest = t.effective_from",
        (coerce.store_day(on),),
    )
    return {str(row["funder_id"]): to_record(row) for row in rows}


def changes_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Every renegotiation in a window, with the funder it belongs to."""
    return database.query_all(
        "SELECT t.effective_from AS effective_from, f.reference AS funder, "
        "t.minimum_weekly_minutes AS minimum_weekly_minutes, t.notice_days AS notice_days, "
        "t.uplift_bp AS uplift_bp "
        "FROM funder_terms t JOIN funders f ON f.id = t.funder_id "
        "WHERE t.effective_from BETWEEN ? AND ? "
        "ORDER BY t.effective_from, f.reference",
        (coerce.store_day(start), coerce.store_day(end)),
    )


def delivered_minutes_by_funder(database: Database, *, start: date, end: date) -> dict[str, int]:
    """Minutes actually delivered for each funder's clients in a window."""
    rows = database.query_all(
        CLOSED_VISITS + "SELECT c.funder_id AS funder_id, SUM(v.reported_minutes) AS minutes "
        "FROM closed_visits v JOIN clients c ON c.id = v.client_id "
        "WHERE v.visit_date BETWEEN ?1 AND ?2 AND v.reported_minutes IS NOT NULL "
        "GROUP BY c.funder_id",
        (coerce.store_day(start), coerce.store_day(end)),
    )
    return {str(row["funder_id"]): int(row["minutes"] or 0) for row in rows}
