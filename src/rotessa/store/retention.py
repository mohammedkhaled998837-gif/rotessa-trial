"""The retention a funder is holding back, as the report reads it."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store import ledger
from rotessa.store.database import Database


def retained_between(database: Database, *, start: date, end: date) -> list[Row]:
    """Retention taken on issue and released on withdrawal."""
    return ledger.movements(
        database,
        start=start,
        end=end,
        select="""
        SELECT m.funder, m.number, m.day_on AS issued_on,
               direction * i.retained_cents AS retained_cents
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        WHERE direction != 0 AND i.retained_cents > 0 ORDER BY m.funder, m.day_on
    """,
    )


def retained_held(database: Database, *, as_of: date) -> list[Row]:
    """Unreversed retention at close of day."""
    return ledger.movements(
        database,
        end=as_of,
        select="""
        SELECT m.funder, m.number, m.issued_on, i.retained_cents
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        WHERE direction != 0 AND i.retained_cents > 0
        GROUP BY m.invoice_id HAVING sum(direction) > 0 ORDER BY m.funder, m.issued_on
    """,
    )
