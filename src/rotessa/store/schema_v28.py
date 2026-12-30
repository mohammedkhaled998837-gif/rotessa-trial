"""Migration 28: instalments a funder agreed to pay an invoice by.

A funder who cannot settle an invoice in one payment agrees a schedule, and until
now the tool had nowhere to put it: the invoice stayed a single claim with one due
date, so the agreement lived in an email and the ageing report chased a date
nobody had agreed to.

The schedule is a record, not a second ledger. Payments still settle the invoice
as one claim, because splitting a payment across instalments is arithmetic the
funder's own statement does not do either.
"""

from __future__ import annotations

MIGRATION_28_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE invoice_instalments (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        sequence INTEGER NOT NULL CHECK (sequence > 0),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        due_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (invoice_id, sequence)
    )
    """,
    "CREATE INDEX invoice_instalments_by_due ON invoice_instalments (due_on, invoice_id)",
)
