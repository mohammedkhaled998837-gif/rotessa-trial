"""Append-only schema migrations.

The list below is the only way the schema changes. A migration, once released,
is never edited: its statements are frozen, and a correction arrives as the
next version. Applying checks that the released versions are contiguous from
1 to N before touching anything, so a gap or a duplicated version is reported
instead of silently leaving the database half-built.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import StorageError
from rotessa.store import schema_v36, schema_v37
from rotessa.store.database import Database
from rotessa.store.schema_v1 import MIGRATION_1_STATEMENTS
from rotessa.store.schema_v2 import MIGRATION_2_STATEMENTS
from rotessa.store.schema_v3 import MIGRATION_3_STATEMENTS
from rotessa.store.schema_v4 import MIGRATION_4_STATEMENTS
from rotessa.store.schema_v5 import MIGRATION_5_STATEMENTS
from rotessa.store.schema_v6 import MIGRATION_6_STATEMENTS
from rotessa.store.schema_v7 import MIGRATION_7_STATEMENTS
from rotessa.store.schema_v8 import MIGRATION_8_STATEMENTS
from rotessa.store.schema_v9 import MIGRATION_9_STATEMENTS
from rotessa.store.schema_v10 import MIGRATION_10_STATEMENTS
from rotessa.store.schema_v11 import MIGRATION_11_STATEMENTS
from rotessa.store.schema_v12 import MIGRATION_12_STATEMENTS
from rotessa.store.schema_v13 import MIGRATION_13_STATEMENTS
from rotessa.store.schema_v14 import MIGRATION_14_STATEMENTS
from rotessa.store.schema_v15 import MIGRATION_15_STATEMENTS
from rotessa.store.schema_v16 import MIGRATION_16_STATEMENTS
from rotessa.store.schema_v17 import MIGRATION_17_STATEMENTS
from rotessa.store.schema_v18 import MIGRATION_18_STATEMENTS
from rotessa.store.schema_v19 import MIGRATION_19_STATEMENTS
from rotessa.store.schema_v20 import MIGRATION_20_STATEMENTS
from rotessa.store.schema_v21 import MIGRATION_21_STATEMENTS
from rotessa.store.schema_v22 import MIGRATION_22_STATEMENTS
from rotessa.store.schema_v23 import MIGRATION_23_STATEMENTS
from rotessa.store.schema_v24 import MIGRATION_24_STATEMENTS
from rotessa.store.schema_v25 import MIGRATION_25_STATEMENTS
from rotessa.store.schema_v26 import MIGRATION_26_STATEMENTS
from rotessa.store.schema_v27 import MIGRATION_27_STATEMENTS
from rotessa.store.schema_v28 import MIGRATION_28_STATEMENTS
from rotessa.store.schema_v29 import MIGRATION_29_STATEMENTS
from rotessa.store.schema_v30 import MIGRATION_30_STATEMENTS
from rotessa.store.schema_v31 import MIGRATION_31_STATEMENTS
from rotessa.store.schema_v32 import MIGRATION_32_STATEMENTS
from rotessa.store.schema_v33 import MIGRATION_33_STATEMENTS
from rotessa.store.schema_v34 import MIGRATION_34_STATEMENTS
from rotessa.store.schema_v35 import MIGRATION_35_STATEMENTS


@dataclass(frozen=True, slots=True)
class Migration:
    """One released schema version."""

    version: int
    name: str
    statements: tuple[str, ...]


MIGRATIONS: tuple[Migration, ...] = (
    Migration(version=1, name="core home care", statements=MIGRATION_1_STATEMENTS),
    Migration(version=2, name="funder rate schedule", statements=MIGRATION_2_STATEMENTS),
    Migration(version=3, name="medication record", statements=MIGRATION_3_STATEMENTS),
    Migration(version=4, name="credit notes", statements=MIGRATION_4_STATEMENTS),
    Migration(version=5, name="incident record", statements=MIGRATION_5_STATEMENTS),
    Migration(version=6, name="pay run voids", statements=MIGRATION_6_STATEMENTS),
    Migration(version=7, name="carer pay schedule", statements=MIGRATION_7_STATEMENTS),
    Migration(version=8, name="carer credentials", statements=MIGRATION_8_STATEMENTS),
    Migration(version=9, name="visit notes", statements=MIGRATION_9_STATEMENTS),
    Migration(version=10, name="client risks", statements=MIGRATION_10_STATEMENTS),
    Migration(version=11, name="carer weekly patterns", statements=MIGRATION_11_STATEMENTS),
    Migration(version=12, name="published rota weeks", statements=MIGRATION_12_STATEMENTS),
    Migration(version=13, name="invoice reminders", statements=MIGRATION_13_STATEMENTS),
    Migration(version=14, name="client care pauses", statements=MIGRATION_14_STATEMENTS),
    Migration(version=15, name="client access notes", statements=MIGRATION_15_STATEMENTS),
    Migration(version=16, name="client contacts", statements=MIGRATION_16_STATEMENTS),
    Migration(version=17, name="incident follow-up", statements=MIGRATION_17_STATEMENTS),
    Migration(version=18, name="complaints", statements=MIGRATION_18_STATEMENTS),
    Migration(version=19, name="carer payments", statements=MIGRATION_19_STATEMENTS),
    Migration(version=20, name="carer supervision", statements=MIGRATION_20_STATEMENTS),
    Migration(version=21, name="carer absence", statements=MIGRATION_21_STATEMENTS),
    Migration(version=22, name="carer training", statements=MIGRATION_22_STATEMENTS),
    Migration(version=23, name="client evacuation plans", statements=MIGRATION_23_STATEMENTS),
    Migration(version=24, name="returned medicine", statements=MIGRATION_24_STATEMENTS),
    Migration(
        version=25,
        name="invoice disputes",
        statements=MIGRATION_25_STATEMENTS,
    ),
    Migration(
        version=26,
        name="invoice write-offs",
        statements=MIGRATION_26_STATEMENTS,
    ),
    Migration(
        version=27,
        name="written-off invoice state",
        statements=MIGRATION_27_STATEMENTS,
    ),
    Migration(
        version=28,
        name="invoice instalments",
        statements=MIGRATION_28_STATEMENTS,
    ),
    Migration(
        version=29,
        name="invoice refunds",
        statements=MIGRATION_29_STATEMENTS,
    ),
    Migration(
        version=30,
        name="funder arrears limit",
        statements=MIGRATION_30_STATEMENTS,
    ),
    Migration(
        version=31,
        name="invoice retention",
        statements=MIGRATION_31_STATEMENTS,
    ),
    Migration(
        version=32,
        name="funder contract terms",
        statements=MIGRATION_32_STATEMENTS,
    ),
    Migration(
        version=33,
        name="funder notice",
        statements=MIGRATION_33_STATEMENTS,
    ),
    Migration(
        version=34,
        name="notice withdrawal",
        statements=MIGRATION_34_STATEMENTS,
    ),
    Migration(version=35, name="invoice void day", statements=MIGRATION_35_STATEMENTS),
    Migration(
        version=36, name="dated invoice terms", statements=schema_v36.MIGRATION_36_STATEMENTS
    ),
    Migration(
        version=37,
        name="corrections and funded visits",
        statements=schema_v37.MIGRATION_37_STATEMENTS,
    ),
)

_SCHEMA_TABLE = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    applied_at TEXT NOT NULL
)
"""


def check_contiguity(migrations: tuple[Migration, ...] | None = None) -> None:
    """Refuse a release train whose versions are not 1..N in order."""
    train = MIGRATIONS if migrations is None else migrations
    versions = [migration.version for migration in train]
    expected = list(range(1, len(train) + 1))
    if versions != expected:
        raise StorageError(
            "schema migrations are not contiguous",
            hint="versions must run 1..N with no gap and no repeat",
            context={"versions": ",".join(str(v) for v in versions)},
        )


def applied_versions(database: Database) -> list[int]:
    """Versions already recorded in the database, oldest first."""
    database.execute(_SCHEMA_TABLE)
    rows = database.query_all("SELECT version FROM schema_migrations ORDER BY version")
    return [int(row["version"]) for row in rows]


def pending_migrations(database: Database) -> list[Migration]:
    """Migrations the database has not applied yet."""
    check_contiguity()
    done = set(applied_versions(database))
    return [migration for migration in MIGRATIONS if migration.version not in done]


def apply_migrations(
    database: Database, *, applied_at: str, business_day: date | None = None
) -> list[int]:
    """Apply every pending migration, each in its own transaction.

    Returns the versions applied by this call. One version's statements either
    all land or none do: a failure inside version N leaves the database at
    N-1 with the error surfaced, never half-migrated.
    """
    check_contiguity()
    database.execute(_SCHEMA_TABLE)
    done = set(applied_versions(database))
    if done and max(done) > len(MIGRATIONS):
        raise StorageError(
            "database schema is newer than this build",
            hint="upgrade Rotessa before opening this database",
            context={"database_version": str(max(done)), "build_version": str(len(MIGRATIONS))},
        )
    applied: list[int] = []
    for migration in MIGRATIONS:
        if migration.version in done:
            continue
        with database.transaction() as connection:
            # Statements run through the wrapper so a rejected DDL statement
            # arrives as a typed StorageError rather than a raw sqlite one.
            for statement in migration.statements:
                database.execute(statement)
            if migration.version == 36:
                schema_v36.seed_existing(
                    database, business_day.isoformat() if business_day else applied_at[:10]
                )
            connection.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, applied_at),
            )
        applied.append(migration.version)
    return applied


def schema_version(database: Database) -> int:
    """The highest applied version, or 0 for an empty database."""
    versions = applied_versions(database)
    return max(versions) if versions else 0
