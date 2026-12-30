"""Migration 9: the note a carer writes about the visit they just made.

A visit record says it happened and how long it took. It cannot say what the
carer saw: that the client had not eaten, that the front door was unlocked, that
a bruise was new. That is the note, and it is the part of the record a
safeguarding concern is actually found in.

A note belongs to a visit that has started, because a note is a report of care
delivered, and it is never edited: a correction is another note.
"""

from __future__ import annotations

MIGRATION_9_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE visit_notes (
        id TEXT PRIMARY KEY,
        visit_id TEXT NOT NULL REFERENCES visits(id),
        note TEXT NOT NULL,
        recorded_at TEXT NOT NULL,
        recorded_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX visit_notes_by_visit ON visit_notes (visit_id, recorded_at)",
)
