"""Migration 4: credit notes as records of their own.

An invoice can be reduced without being voided: a funder queries part of a
period, a visit turns out to have been recorded twice, a goodwill adjustment is
agreed. The invoice already carries a ``credited_cents`` total, but a total
alone cannot answer "why, when, and who agreed it".

So a credit note is a row: how much, on which day, for what reason, by whom.
``invoices.credited_cents`` stays as the running total the balance is computed
from, written in the same transaction as the note that changed it.
"""

from __future__ import annotations

MIGRATION_4_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE credit_notes (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        reason TEXT NOT NULL,
        issued_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX credit_notes_by_invoice ON credit_notes (invoice_id, issued_on)
    """,
)
