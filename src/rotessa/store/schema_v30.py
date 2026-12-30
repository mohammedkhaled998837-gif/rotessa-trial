"""Migration 30: how much a funder may owe before a new invoice is refused.

An agency that keeps invoicing a funder who has stopped paying is lending money it
never agreed to lend. The limit is a column rather than a setting because it is
agreed per funder, and zero means no limit, which is what an agency that has not
thought about it should get: a refusal out of nowhere is worse than a debt.
"""

from __future__ import annotations

MIGRATION_30_STATEMENTS: tuple[str, ...] = (
    """
    ALTER TABLE funders ADD COLUMN arrears_limit_cents INTEGER NOT NULL DEFAULT 0
        CHECK (arrears_limit_cents >= 0)
    """,
)
