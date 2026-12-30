"""Migration 14: a stretch of time when a client's care is paused.

A client goes into hospital, and the care stops: not because the plan changed
and not because the funder ended, but because nobody is at home to receive it.
Before this migration the only way to say that was to cancel each visit by hand
and remember to start again, which is how a client comes home to a week with no
visits on it.

A pause is a dated period with a reason, and the rota reads it: no visits are
generated inside it and none can be assigned inside it.
"""

from __future__ import annotations

MIGRATION_14_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE client_pauses (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        starts_on TEXT NOT NULL,
        ends_on TEXT NOT NULL,
        reason TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        CHECK (ends_on >= starts_on)
    )
    """,
    "CREATE INDEX client_pauses_by_client ON client_pauses (client_id, starts_on, ends_on)",
)
