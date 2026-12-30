"""Migration 20: the supervision a carer receives, and when the next one is due.

A care worker is not a lone operator: they are supervised, appraised, and spot
checked, and an inspection asks for the record of it. Nothing in the tool held
that, so "when was Nadia last supervised?" had no answer and the answer lived in
a manager's diary.

A supervision is a dated conversation with a supervisor, a kind, and the day the
next one falls due. Keeping the next date on the row rather than computing it
means the manager who agreed to meet sooner can record that, and the tool chases
what was agreed rather than what a formula assumed.
"""

from __future__ import annotations

MIGRATION_20_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE supervisions (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        kind TEXT NOT NULL,
        held_on TEXT NOT NULL,
        supervisor TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        next_due_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, kind, held_on)
    )
    """,
    "CREATE INDEX supervisions_by_carer ON supervisions (carer_id, held_on)",
    "CREATE INDEX supervisions_by_due ON supervisions (next_due_on)",
)
