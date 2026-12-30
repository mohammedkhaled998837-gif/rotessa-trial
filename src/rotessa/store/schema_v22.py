"""Migration 22: the training a carer has done, and when it runs out.

A rota asks for a skill; a skill is only worth something if there is evidence
behind it. Nothing in the tool held the evidence, so "is Nadia's moving and
handling current?" had no answer, and the answer lived in a folder.

A training row is a course, the day it was completed, and the day it lapses.
Expiry is a column rather than a formula because courses renew on different
rhythms, and the certificate in the folder is the authority on the date.
"""

from __future__ import annotations

MIGRATION_22_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE trainings (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        course TEXT NOT NULL,
        completed_on TEXT NOT NULL,
        expires_on TEXT,
        provider TEXT NOT NULL DEFAULT '',
        reference TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, course, completed_on)
    )
    """,
    "CREATE INDEX trainings_by_carer ON trainings (carer_id, completed_on)",
    "CREATE INDEX trainings_by_course ON trainings (course, expires_on)",
)
