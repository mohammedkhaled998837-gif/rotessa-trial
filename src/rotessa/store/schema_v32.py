"""Migration 32: the terms a funder contract is agreed on.

A contract is not only a rate. The funder agrees a floor on the care it will pay for
each week, a notice period before either side may end it, and the uplift it will
carry on the next review. Those three numbers decide whether a week's work is
covered and whether leaving the contract is allowed, and until now they lived
nowhere but the signed paper.

They are dated like a rate, because a contract is renegotiated rather than
replaced: the terms in force on a day are the latest ones that start on or before
it, which is the same rule the rate schedules already use.
"""

from __future__ import annotations

MIGRATION_32_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE funder_terms (
        id TEXT PRIMARY KEY,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        effective_from TEXT NOT NULL,
        minimum_weekly_minutes INTEGER NOT NULL CHECK (minimum_weekly_minutes >= 0),
        notice_days INTEGER NOT NULL CHECK (notice_days >= 0),
        uplift_bp INTEGER NOT NULL DEFAULT 0 CHECK (uplift_bp >= 0),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL CHECK (length(trim(created_by)) > 0),
        UNIQUE (funder_id, effective_from)
    )
    """,
    "CREATE INDEX funder_terms_by_funder ON funder_terms (funder_id, effective_from)",
)
