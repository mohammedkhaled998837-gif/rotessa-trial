"""Migration 2: a funder's rate has a date it starts on.

A contract is renegotiated mid-year. Before this migration the funder carried
one rate, so an invoice for a period that spanned the renegotiation priced
every minute at whichever rate happened to be current when the invoice was
built - history silently repriced, which is the one thing a funder will always
catch.

Now each rate is a row with the day it takes effect, and a visit is priced at
the rate in force on the day the care was delivered. The funder's own
``hourly_rate_cents`` stays as the rate before any scheduled change, so a
database that never schedules a change prices exactly as it did.
"""

from __future__ import annotations

MIGRATION_2_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE funder_rates (
        id TEXT PRIMARY KEY,
        funder_id TEXT NOT NULL REFERENCES funders(id),
        effective_from TEXT NOT NULL,
        hourly_rate_cents INTEGER NOT NULL CHECK (hourly_rate_cents > 0),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (funder_id, effective_from)
    )
    """,
    """
    CREATE INDEX funder_rates_by_funder ON funder_rates (funder_id, effective_from)
    """,
)
