"""Migration 16: who to ring about a client, and who to ring in an emergency.

A carer at the door with a client on the floor needs one number, and the office
needs to know it is the right one. Before this migration the client record held
a single telephone field, which is the client's own line: no use at all when the
client cannot answer it.

A contact is a person with a relationship and a number, and one of them is
flagged as the emergency contact. The flag is a column rather than an ordering
convention because the day sheet has to find it without guessing.
"""

from __future__ import annotations

MIGRATION_16_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE client_contacts (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        name TEXT NOT NULL,
        relationship TEXT NOT NULL DEFAULT '',
        telephone TEXT NOT NULL,
        is_emergency INTEGER NOT NULL DEFAULT 0 CHECK (is_emergency IN (0, 1)),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (client_id, telephone)
    )
    """,
    "CREATE INDEX client_contacts_by_client ON client_contacts (client_id, is_emergency DESC)",
)
