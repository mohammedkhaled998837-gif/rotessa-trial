"""Migration 25: money a funder is holding back while they query it.

A funder who queries three visits does not pay for them and does not refuse the
rest. Until now the tool had two answers, owed or credited, so a part-disputed
invoice showed the whole amount as overdue: the ageing report chased money the
funder had already explained they were not sending yet.

The dispute is a row rather than a column because it has a life: it is opened
with a reason, and it is settled one way or the other, and both of those are a
date and a sentence somebody will be asked for later.
"""

from __future__ import annotations

MIGRATION_25_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE invoice_disputes (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        reason TEXT NOT NULL,
        opened_on TEXT NOT NULL,
        resolved_on TEXT,
        outcome TEXT,
        note TEXT,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        CHECK ((resolved_on IS NULL) = (outcome IS NULL))
    )
    """,
    "CREATE INDEX invoice_disputes_by_invoice ON invoice_disputes (invoice_id, opened_on)",
    """
    CREATE INDEX invoice_disputes_open ON invoice_disputes (invoice_id)
    WHERE resolved_on IS NULL
    """,
)
