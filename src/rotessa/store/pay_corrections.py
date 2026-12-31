"""Pay differences stay pending until attached to a live run."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.database import Database


def record(
    database: Database, correction_id: str, visit_id: str, posted: date, minutes: int, rate: int
) -> None:
    database.execute(
        "INSERT INTO pay_corrections (id, visit_id, posted_on, minutes, rate_cents) "
        "VALUES (?, ?, ?, ?, ?)",
        (correction_id, visit_id, posted.isoformat(), minutes, rate),
    )


def pending(database: Database, through: date) -> list[Row]:
    return database.query_all(
        """SELECT c.*, v.carer_id FROM pay_corrections c JOIN visits v ON v.id = c.visit_id
           WHERE c.posted_on <= ? AND NOT EXISTS (
               SELECT 1 FROM pay_lines p WHERE p.correction_id = c.id AND p.voided_at IS NULL
           ) ORDER BY c.posted_on, c.rowid""",
        (through.isoformat(),),
    )


def original_minutes(database: Database, carer_id: str, start: date, end: date) -> dict[str, int]:
    """Exclude differences paid separately from the original run's comparison."""
    return {
        r["visit_id"]: r["minutes"]
        for r in database.query_all(
            """SELECT c.visit_id, v.minutes_delivered - sum(c.minutes) AS minutes
           FROM pay_corrections c JOIN visits v ON c.visit_id = v.id
           WHERE v.carer_id = ? AND v.visit_date BETWEEN ? AND ? GROUP BY c.visit_id""",
            (carer_id, start.isoformat(), end.isoformat()),
        )
    }


def adjustment(database: Database, correction_id: str) -> tuple[int, int]:
    row = database.query_one(
        "SELECT minutes, rate_cents FROM pay_corrections WHERE id = ?", (correction_id,)
    )
    if row is None:
        raise ValueError("missing pay correction")
    return row["minutes"], row["rate_cents"]
