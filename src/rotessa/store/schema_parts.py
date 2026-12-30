"""Column lists that two migrations both have to say out loud.

A migration is a historical document: it says what the schema was at that
version, so it cannot simply be edited when a later one changes the same table.
What it can share is the part that did not change. The pay line columns are
written once here and read by both the migration that created the table and the
one that rebuilt it, so the two cannot describe the same table differently.
"""

from __future__ import annotations

PAY_LINE_COLUMNS = """
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        visits INTEGER NOT NULL CHECK (visits >= 0),
        minutes INTEGER NOT NULL CHECK (minutes >= 0),
        amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0)
"""
