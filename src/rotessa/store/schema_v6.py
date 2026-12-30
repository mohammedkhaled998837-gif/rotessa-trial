"""Migration 6: a pay run can be corrected without rewriting history.

Pay lines were written once per period and never changed, which is right until
somebody runs the wrong fortnight. The fix is not to delete the lines: a deleted
payment is a payment nobody can explain later. Instead a void records who
withdrew the run, when, and why, and the lines stay in the table.

That changes what "one pay line per carer per period" means. The original table
carried it as a UNIQUE constraint, which a voided line would still occupy, so
the table is rebuilt with the rule expressed as a partial unique index over the
live rows only. SQLite cannot drop a table constraint, so the copy is the honest
way to change it.
"""

from __future__ import annotations

from rotessa.store.schema_parts import PAY_LINE_COLUMNS

MIGRATION_6_STATEMENTS: tuple[str, ...] = (
    f"""
    CREATE TABLE pay_lines_rebuilt ({PAY_LINE_COLUMNS},
        voided_at TEXT,
        voided_by TEXT,
        void_reason TEXT NOT NULL DEFAULT ''
    )
    """,
    """
    INSERT INTO pay_lines_rebuilt (
        id, carer_id, period_start, period_end, visits, minutes, amount_cents,
        created_at, created_by
    )
    SELECT id, carer_id, period_start, period_end, visits, minutes, amount_cents,
           created_at, created_by
    FROM pay_lines
    """,
    "DROP TABLE pay_lines",
    "ALTER TABLE pay_lines_rebuilt RENAME TO pay_lines",
    "CREATE INDEX idx_pay_lines_carer ON pay_lines (carer_id)",
    """
    CREATE UNIQUE INDEX pay_lines_live
        ON pay_lines (carer_id, period_start, period_end)
        WHERE voided_at IS NULL
    """,
)
