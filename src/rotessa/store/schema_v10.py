"""Migration 10: the risks a client carries, and when they were last reviewed.

A care plan says what to do; a risk assessment says what can go wrong doing it.
They are reviewed on their own cycle, and the review date is the thing an
inspection asks for, so it is a column rather than a note in a document.

A high moving-and-handling risk is also the reason a visit needs a carer who has
been trained for it, which is why the kind is a closed set: the tool reads it.
"""

from __future__ import annotations

MIGRATION_10_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE client_risks (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        kind TEXT NOT NULL,
        level TEXT NOT NULL,
        assessment TEXT NOT NULL,
        assessed_on TEXT NOT NULL,
        review_due_on TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (client_id, kind, assessed_on)
    )
    """,
    "CREATE INDEX client_risks_by_client ON client_risks (client_id, kind, assessed_on)",
    "CREATE INDEX client_risks_by_review ON client_risks (review_due_on)",
)
