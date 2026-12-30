"""Migration 11: the days of the week a carer never works.

Leave is a period and it is booked. A carer who does not work Fridays is not on
leave every Friday; they have a pattern, and a rota that ignores it keeps
offering them the same day every week and then recording it as a conflict.

The pattern is a weekday rather than a date because it repeats, and it carries a
note because "college day" is the reason a coordinator needs when a client asks.
"""

from __future__ import annotations

MIGRATION_11_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE carer_patterns (
        id TEXT PRIMARY KEY,
        carer_id TEXT NOT NULL REFERENCES carers(id),
        weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
        note TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        UNIQUE (carer_id, weekday)
    )
    """,
    "CREATE INDEX carer_patterns_by_carer ON carer_patterns (carer_id, weekday)",
)
