"""Migration 7: a carer's pay rate has a date it starts on.

The funder side learned this in migration 2: a contract is renegotiated, and
the day it starts decides which visits it prices. Carers get rises for exactly
the same reason, and a pay run that repriced a whole period at the newest rate
would be wrong in the direction that costs somebody money.

The carer's own ``pay_rate_cents`` stays as the rate before any scheduled
change, so a database with no schedule pays exactly as it did.
"""

from __future__ import annotations

MIGRATION_7_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE carer_rates (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        effective_from TEXT NOT NULL,
        pay_rate_cents INTEGER NOT NULL CHECK (pay_rate_cents > 0),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, effective_from)
    )
    """,
    "CREATE INDEX carer_rates_by_carer ON carer_rates (carer_id, effective_from)",
)
