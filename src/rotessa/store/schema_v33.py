"""Migration 33: notice served on a funder contract.

The terms say how much notice either side owes before a contract ends. Serving it is an event
with a date, and the day it takes effect is arithmetic from that date: the notice in force on
the day it was served, counted forward. Keeping the served day and the computed end day apart
means a renegotiated notice period cannot quietly move a contract that is already ending.
"""

from __future__ import annotations

MIGRATION_33_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE funder_notices (
        id TEXT PRIMARY KEY,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        served_on TEXT NOT NULL,
        notice_days INTEGER NOT NULL CHECK (notice_days >= 0),
        ends_on TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
        UNIQUE (funder_id, served_on)
    )
    """,
    "CREATE INDEX funder_notices_by_end ON funder_notices (ends_on)",
)
