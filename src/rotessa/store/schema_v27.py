"""Migration 27: let an invoice be written off.

Version 26 recorded the write-off rows, but the invoice's own state could not
say what they meant: the table's CHECK still allowed only the five states it was
created with, so an invoice whose balance was given up on had to keep reading as
issued or part paid. SQLite cannot alter a constraint, so the table is rebuilt
with the wider list, and the rows move across unchanged.

Foreign keys are deferred for the length of the rebuild: the child tables point
at ``invoices``, and the table is dropped and renamed inside one transaction, so
the check that matters is the one at the commit, where the parent exists again
under its own name.
"""

from __future__ import annotations

INVOICE_COLUMNS = (
    "id, number, funder_id, period_start, period_end, state, issued_on, due_on, "
    "minutes_billed, subtotal_cents, tax_cents, total_cents, credited_cents, "
    "created_at, updated_at"
)

MIGRATION_27_STATEMENTS: tuple[str, ...] = (
    "PRAGMA defer_foreign_keys = ON",
    """
    CREATE TABLE invoices_rebuilt (
        id TEXT PRIMARY KEY,
        number TEXT NOT NULL UNIQUE,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        state TEXT NOT NULL CHECK (
            state IN ('draft', 'issued', 'part_paid', 'paid', 'written_off', 'void')
        ),
        issued_on TEXT,
        due_on TEXT,
        minutes_billed INTEGER NOT NULL CHECK (minutes_billed >= 0),
        subtotal_cents INTEGER NOT NULL CHECK (subtotal_cents >= 0),
        tax_cents INTEGER NOT NULL CHECK (tax_cents >= 0),
        total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
        credited_cents INTEGER NOT NULL DEFAULT 0 CHECK (credited_cents >= 0),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        CHECK (period_start <= period_end)
    )
    """,
    f"INSERT INTO invoices_rebuilt ({INVOICE_COLUMNS}) SELECT {INVOICE_COLUMNS} FROM invoices",
    "DROP TABLE invoices",
    "ALTER TABLE invoices_rebuilt RENAME TO invoices",
    "CREATE INDEX idx_invoices_funder ON invoices (funder_id, state)",
)
