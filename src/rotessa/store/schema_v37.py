"""Signed payroll adjustments and the delivery detail supporting new invoice lines."""

from __future__ import annotations

MIGRATION_37_STATEMENTS = (
    """
    CREATE TABLE pay_corrections (
        id TEXT PRIMARY KEY,
        visit_id TEXT NOT NULL REFERENCES visits(id),
        posted_on TEXT NOT NULL,
        minutes INTEGER NOT NULL CHECK (minutes <> 0),
        rate_cents INTEGER NOT NULL CHECK (rate_cents >= 0)
    )
    """,
    """
    CREATE TABLE pay_lines_new (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        visits INTEGER NOT NULL CHECK (visits >= 0),
        minutes INTEGER NOT NULL,
        amount_cents INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
        voided_at TEXT,
        voided_by TEXT,
        void_reason TEXT NOT NULL DEFAULT '',
        paid_on TEXT,
        paid_by TEXT,
        payment_reference TEXT,
        correction_id TEXT REFERENCES pay_corrections(id),
        CHECK (correction_id IS NOT NULL OR (minutes >= 0 AND amount_cents >= 0))
    )
    """,
    """INSERT INTO pay_lines_new SELECT p.*, NULL FROM pay_lines p ORDER BY rowid""",
    "DROP TABLE pay_lines",
    "ALTER TABLE pay_lines_new RENAME TO pay_lines",
    "CREATE INDEX idx_pay_lines_carer ON pay_lines (carer_id)",
    "CREATE INDEX pay_lines_by_paid ON pay_lines (paid_on)",
    """CREATE UNIQUE INDEX pay_lines_live ON pay_lines (carer_id, period_start, period_end)
       WHERE voided_at IS NULL AND correction_id IS NULL""",
    """CREATE UNIQUE INDEX one_live_correction ON pay_lines (correction_id)
       WHERE voided_at IS NULL AND correction_id IS NOT NULL""",
    "ALTER TABLE invoice_pricing ADD COLUMN notice TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE invoice_pricing ADD COLUMN by_rate INTEGER NOT NULL DEFAULT 0",
    """
    CREATE TABLE invoice_visits (
        invoice_id TEXT NOT NULL REFERENCES invoices(id),
        visit_id TEXT NOT NULL REFERENCES visits(id),
        funded INTEGER NOT NULL CHECK (funded >= 0),
        unfunded INTEGER NOT NULL CHECK (unfunded >= 0),
        rate_cents INTEGER NOT NULL,
        PRIMARY KEY (invoice_id, visit_id)
    )
    """,
    "CREATE INDEX invoice_visits_by_visit ON invoice_visits (visit_id)",
)
