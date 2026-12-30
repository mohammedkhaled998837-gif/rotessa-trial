"""The retention a funder is holding back, as the report reads it."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store.database import Database


def retained_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Every invoice issued in a window that had a retention taken off it."""
    return database.query_all(
        "SELECT f.reference AS funder, i.number AS number, i.issued_on AS issued_on, "
        "       i.retained_cents AS retained_cents "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.issued_on BETWEEN ? AND ? AND i.retained_cents > 0 "
        "ORDER BY f.reference, i.issued_on",
        (start.isoformat(), end.isoformat()),
    )


def retained_held(database: Database, *, as_of: date) -> list[Row]:
    """Every invoice that still has money held back on it, up to a day.

    A void invoice is left out: it was withdrawn, so nothing is being held on it.
    The rows carry the issue date rather than the period, because that is the day
    the agency stopped being paid the whole claim and started waiting.
    """
    return database.query_all(
        "SELECT f.reference AS funder, i.number AS number, i.issued_on AS issued_on, "
        "       i.retained_cents AS retained_cents "
        "FROM invoices i JOIN funders f ON f.id = i.funder_id "
        "WHERE i.retained_cents > 0 AND i.state != 'void' AND i.issued_on <= ? "
        "ORDER BY f.reference, i.issued_on",
        (as_of.isoformat(),),
    )
