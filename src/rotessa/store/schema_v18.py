"""Migration 18: a complaint, its clock, and its answer.

A complaint about care is not an incident: an incident is something that
happened to a client, and a complaint is somebody saying the agency did not do
well enough. The distinction matters because a complaint carries statutory
timescales. It must be acknowledged quickly and answered within a set period,
and an agency that loses track of one is failing an inspection before it has
answered anything.

So the row keeps four days: when it arrived, when it was acknowledged, when the
answer went out, and when it was closed. The timescales themselves live in the
domain layer, where they can be argued about without a migration.
"""

from __future__ import annotations

MIGRATION_18_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE complaints (
        id TEXT PRIMARY KEY,
        reference TEXT NOT NULL UNIQUE,
        client_id TEXT REFERENCES clients(id),
        raised_by TEXT NOT NULL,
        received_on TEXT NOT NULL,
        summary TEXT NOT NULL,
        acknowledged_on TEXT,
        responded_on TEXT,
        closed_on TEXT,
        outcome TEXT NOT NULL DEFAULT '',
        state TEXT NOT NULL DEFAULT 'open',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX complaints_by_received ON complaints (received_on)",
    "CREATE INDEX complaints_by_state ON complaints (state, received_on)",
)
