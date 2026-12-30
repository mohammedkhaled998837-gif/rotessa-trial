"""Migration 31: money a funder holds back from every invoice until the end.

A retention is an ordinary arrangement in contracted care: the funder pays most of
an invoice and keeps a percentage until the period is closed, so there is something
to set against a dispute at the end. Until now the only way to record it was to
invoice less than was delivered, which loses the evidence that the money is owed.

Two columns rather than one, because the rate belongs to the contract and the
amount belongs to the invoice: a rate that changes next month must not rewrite what
was already retained.
"""

from __future__ import annotations

MIGRATION_31_STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE funders ADD COLUMN retained_bp INTEGER NOT NULL DEFAULT 0
        CHECK (retained_bp >= 0 AND retained_bp <= 10000)
    """,
    """
    ALTER TABLE invoices ADD COLUMN retained_cents INTEGER NOT NULL DEFAULT 0
        CHECK (retained_cents >= 0)
    """,
)
