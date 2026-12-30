"""Migration 17: what was done about an incident, and whether it is closed.

Recording an incident is the easy half. An inspector's next question is what the
agency did about it and whether the answer is finished, and until now the tool
had a single free-text `action_taken` field and no idea whether anybody had
actually done anything.

An action is a row: what will be done, who owns it, and the day it is due. An
incident is closed when somebody says so, and the schema keeps the day and the
name so a closed incident can be read years later without asking who closed it.
"""

from __future__ import annotations

MIGRATION_17_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE incident_actions (
        id TEXT PRIMARY KEY,
        incident_id TEXT NOT NULL REFERENCES incidents(id),
        description TEXT NOT NULL,
        owner TEXT NOT NULL,
        due_on TEXT NOT NULL,
        done_on TEXT,
        done_by TEXT,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX incident_actions_by_incident ON incident_actions (incident_id, due_on)",
    "CREATE INDEX incident_actions_by_due ON incident_actions (due_on)",
    "ALTER TABLE incidents ADD COLUMN state TEXT NOT NULL DEFAULT 'open'",
    "ALTER TABLE incidents ADD COLUMN closed_on TEXT",
    "ALTER TABLE incidents ADD COLUMN closed_by TEXT",
)
