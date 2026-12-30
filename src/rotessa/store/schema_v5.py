"""Migration 5: incidents, because some things must be written down.

A fall, a missed medicine, a safeguarding concern: the care record has to hold
what happened, when, how serious it was, and what was done about it. That is a
different thing from a visit note - an incident outlives the visit it happened
on, may have no visit at all, and is what an inspector asks to see first.

Severity is a closed set rather than free text, so a count by severity means
the same thing in every report.
"""

from __future__ import annotations

MIGRATION_5_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE incidents (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        visit_id TEXT REFERENCES visits(id),
        occurred_on TEXT NOT NULL,
        category TEXT NOT NULL CHECK (
            category IN ('fall', 'medication', 'safeguarding', 'injury', 'other')
        ),
        severity TEXT NOT NULL CHECK (severity IN ('low', 'medium', 'high')),
        summary TEXT NOT NULL,
        action_taken TEXT NOT NULL DEFAULT '',
        reported_by TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX incidents_by_day ON incidents (occurred_on)
    """,
)
