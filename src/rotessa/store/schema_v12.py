"""Migration 12: the week of rota that was handed to the carers.

A rota becomes a fact the moment it is sent out: carers arrange childcare
around it and clients are told who is coming. Before this migration the tool had
no way to know that a week had already been published, so a move on a published
week looked exactly like a move on a draft.

The publication is a row per week, not a flag on each visit, because publishing
is one act about one week and re-publishing is a second act about the same week.
"""

from __future__ import annotations

MIGRATION_12_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE rota_publications (
        id TEXT PRIMARY KEY,
        week_start TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        published_at TEXT NOT NULL,
        published_by TEXT NOT NULL,
        UNIQUE (week_start)
    )
    """,
)
