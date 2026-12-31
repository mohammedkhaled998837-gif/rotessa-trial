"""Minutes committed to each invoice, including weeks shared with other bills."""

from __future__ import annotations

from datetime import date
from sqlite3 import Row

from rotessa.store import ledger
from rotessa.store.database import Database


def save(
    database: Database, invoice_id: str, visit_id: str, funded: int, unfunded: int, rate: int
) -> None:
    database.execute(
        """INSERT INTO invoice_visits (invoice_id, visit_id, funded, unfunded, rate_cents)
           VALUES (?, ?, ?, ?, ?)""",
        (invoice_id, visit_id, funded, unfunded, rate),
    )


def live(database: Database, client: str, start: date, end: date) -> list[Row]:
    return database.query_all(
        """SELECT i.id, i.number, i.period_start, i.period_end, i.funder_id,
                  sum(CASE WHEN l.funded THEN l.minutes ELSE 0 END) AS billed
           FROM invoices i JOIN invoice_lines l ON l.invoice_id = i.id
           WHERE i.state <> 'void' AND l.client_reference = ?
             AND i.period_end >= ? AND i.period_start <= ?
           GROUP BY i.id ORDER BY i.number""",
        (client, start.isoformat(), end.isoformat()),
    )


def detail(database: Database, invoice_id: str, client_id: str) -> list[Row]:
    return database.query_all(
        """SELECT a.*, v.visit_date FROM invoice_visits a JOIN visits v ON v.id = a.visit_id
           WHERE a.invoice_id = ? AND v.client_id = ?
           ORDER BY v.visit_date, v.window_start_minute""",
        (invoice_id, client_id),
    )


def original_visits(database: Database, invoice_id: str, client_id: str, monday: date) -> list[Row]:
    """Read the minutes known when a pre-split invoice was built, including its opening week."""
    return database.query_all(
        """SELECT v.id, v.visit_date,
                  coalesce((SELECT json_extract(a.detail_json, '$.before') FROM audit_log a
                      WHERE a.entity_id = v.id AND a.action = 'visit.correct_minutes'
                      AND a.id > (SELECT min(b.id) FROM audit_log b WHERE b.entity_id = i.id
                                  AND b.action = 'invoice.build') ORDER BY a.id LIMIT 1),
                      v.minutes_delivered, v.duration_minutes) AS minutes
           FROM visits v JOIN invoices i ON i.id = ?
           WHERE v.client_id = ? AND v.state = 'completed'
             AND v.visit_date BETWEEN ? AND i.period_end
           ORDER BY v.visit_date, v.window_start_minute""",
        (invoice_id, client_id, monday.isoformat()),
    )


def funded_movements(database: Database, start: date, end: date) -> list[Row]:
    return ledger.movements(
        database,
        start=start,
        end=end,
        by_care=True,
        select="""
        SELECT m.direction, m.invoice_id, i.period_start, i.funder_id, l.client_reference,
               l.minutes, l.amount_cents, l.rate_cents
        FROM movements m JOIN invoices i ON i.id = m.invoice_id
        JOIN invoice_lines l ON l.invoice_id = i.id
        WHERE m.direction != 0 AND l.funded
        """,
    )
