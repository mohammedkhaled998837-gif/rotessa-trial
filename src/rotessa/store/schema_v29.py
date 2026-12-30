"""Migration 29: money going back to a funder.

Everything the tool recorded until now moved one way: an invoice asked, a payment
answered, a credit reduced the claim. None of those can say that money was sent
back, so an overpayment sat on the invoice forever and a refund lived in a bank
statement nobody could tie to a claim.

A refund is its own row rather than a negative payment, because a payment is
evidence that money arrived and a refund is evidence that it left: the two are
different facts, and a report that cannot tell them apart cannot reconcile a bank
statement.
"""

from __future__ import annotations

MIGRATION_29_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE invoice_refunds (
        id TEXT PRIMARY KEY,
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
        reason TEXT NOT NULL,
        refunded_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX invoice_refunds_by_invoice ON invoice_refunds (invoice_id, refunded_on)",
)
