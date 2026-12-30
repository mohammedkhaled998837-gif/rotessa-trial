"""Migration 21: a carer's absence, and the conversation on the way back.

A care worker who is off sick leaves a hole in the rota, and an inspection asks
two questions about it: how long were they away, and did anybody sit down with
them before they came back? The second one is the one agencies get caught on,
because nothing writes it down.

So an absence is a row with a kind, a start, an end and the day it was closed,
and a return-to-work interview is a dated row of its own. A long absence cannot
be closed without one: the rule lives in the domain layer, not in a diary.
"""

from __future__ import annotations

MIGRATION_21_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE absences (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        kind TEXT NOT NULL,
        starts_on TEXT NOT NULL,
        ends_on TEXT,
        reason TEXT NOT NULL DEFAULT '',
        return_to_work_on TEXT,
        interviewed_by TEXT NOT NULL DEFAULT '',
        interview_notes TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, starts_on)
    )
    """,
    "CREATE INDEX absences_by_carer ON absences (carer_id, starts_on)",
    "CREATE INDEX absences_by_start ON absences (starts_on, ends_on)",
)
