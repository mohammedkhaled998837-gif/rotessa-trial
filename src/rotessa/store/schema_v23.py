"""Migration 23: how this person gets out of the building in an emergency.

A personal emergency evacuation plan is the document a fire officer asks for and
the one an agency is least likely to have: the exits, where the key is, whether
somebody else lives there, who to ring, and what the person's movement needs are.

One plan per client, replaced when it is reviewed: a stale evacuation route is
worse than none, because the carer will follow it.
"""

from __future__ import annotations

MIGRATION_23_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE peeps (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        exits TEXT NOT NULL,
        key_access TEXT NOT NULL DEFAULT '',
        lives_alone INTEGER NOT NULL CHECK (lives_alone IN (0, 1)),
        contact_name TEXT NOT NULL DEFAULT '',
        contact_phone TEXT NOT NULL DEFAULT '',
        mobility_needs TEXT NOT NULL DEFAULT '',
        reviewed_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (client_id)
    )
    """,
    "CREATE INDEX peeps_by_review ON peeps (reviewed_on)",
)
