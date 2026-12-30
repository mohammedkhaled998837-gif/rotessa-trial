"""Migration 8: what a carer is cleared to do, and until when.

A home-care agency cannot send a carer to a client without a current DBS check
and a right-to-work record, and both expire. Before this migration the only
thing attached to a carer was a skill, which never expires and therefore cannot
answer the question an inspection asks: who is out of date this week?

A credential is a dated fact about a carer, not a flag on the carer: it is
renewed, and the old one stays in the record with the day it was issued.
"""

from __future__ import annotations

MIGRATION_8_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE carer_credentials (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        kind TEXT NOT NULL,
        reference TEXT NOT NULL DEFAULT '',
        issued_on TEXT NOT NULL,
        expires_on TEXT,
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, kind, issued_on)
    )
    """,
    "CREATE INDEX carer_credentials_by_carer ON carer_credentials (carer_id, kind, issued_on)",
    "CREATE INDEX carer_credentials_by_expiry ON carer_credentials (expires_on)",
)
