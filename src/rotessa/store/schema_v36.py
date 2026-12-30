"""Keep agreed rates and the exact terms used for each invoice."""

from rotessa.store.database import Database
from rotessa.store.settings import default_tax_bp

MIGRATION_36_STATEMENTS = (
    """
    CREATE TABLE funder_pricing_changes (
        funder_id TEXT NOT NULL REFERENCES funders(id),
        term TEXT NOT NULL CHECK (term IN ('retention', 'cap')),
        effective_from TEXT NOT NULL,
        value INTEGER,
        migrated INTEGER NOT NULL DEFAULT 0,
        CHECK ((term = 'retention' AND value IS NOT NULL AND value BETWEEN 0 AND 10000)
               OR (term = 'cap' AND (value IS NULL OR value >= 0))),
        PRIMARY KEY (funder_id, term, effective_from, migrated)
    )
    """,
    """
    CREATE TABLE tax_defaults (
        effective_from TEXT NOT NULL,
        tax_bp INTEGER NOT NULL CHECK (tax_bp BETWEEN 0 AND 100000),
        migrated INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (effective_from, migrated)
    )
    """,
    """
    CREATE TABLE invoice_pricing (
        invoice_id TEXT PRIMARY KEY REFERENCES invoices(id),
        replaces_id TEXT REFERENCES invoices(id),
        schedule TEXT NOT NULL,
        tax_reason TEXT NOT NULL,
        description TEXT NOT NULL
    )
    """,
)


def seed_existing(database: Database, day: str) -> None:
    """Record what was observed at upgrade without dating it any earlier."""
    database.execute(
        """INSERT INTO funder_pricing_changes
           SELECT id, 'cap', ?, funded_minutes_per_week, 1 FROM funders
           UNION ALL SELECT id, 'retention', ?, retained_bp, 1 FROM funders""",
        (day, day),
    )
    if database.query_one("SELECT 1 FROM settings WHERE key = 'tax.default_bp'"):
        database.execute(
            "INSERT INTO tax_defaults VALUES (?, ?, 1)", (day, default_tax_bp(database))
        )
