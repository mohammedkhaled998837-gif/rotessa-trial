"""Migration 26: money the agency has decided not to collect.

A funder who refuses a two-pound rounding difference, or a client who has left
with a balance nobody will chase, leaves an invoice that is neither paid nor
wrong. Until now the only answers were a credit note, which says the claim was
never owed, and a void, which withdraws it: writing the balance off says
something different, that it was owed and will not be collected.

It is a row rather than a column because the reason is the record: an auditor
asks who decided this and why, and a single total cannot answer either.
"""

from __future__ import annotations

MIGRATION_26_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE invoice_write_offs (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        reason TEXT NOT NULL,
        written_off_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX invoice_write_offs_by_invoice ON invoice_write_offs (invoice_id, written_off_on)",
)
