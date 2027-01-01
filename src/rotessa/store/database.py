"""The one connection Rotessa talks to SQLite through.

Three promises this module keeps, because the domain layer relies on them:

* **One writer at a time.** Every multi-row write opens ``BEGIN IMMEDIATE``,
  which takes the write lock before any rule re-reads the rows it is about to
  change. A check-then-write sequence therefore cannot interleave with another
  writer, which is the whole reason the rules can be trusted.
* **Nested calls join the outer transaction.** A repository method can call
  another that writes without opening a second transaction, so a partial
  write can never be committed on its own.
* **Database permissions.** On POSIX a new database gets mode ``0600`` and a
  wider mode is tightened on open. On Windows the file's ACL controls access.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

from rotessa.errors import ConfigError, StorageError

DEFAULT_BUSY_TIMEOUT_MS = 5_000

# Python 3.12 deprecated sqlite3's own date and datetime adapters, and a suite that turns
# warnings into errors fails on every query that passes one. These are the same two conversions
# the library used to make, registered by us so the behaviour is ours and does not warn.
sqlite3.register_adapter(date, lambda value: value.isoformat())
sqlite3.register_adapter(
    datetime, lambda value: value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
)
_PRIVATE_MODE = 0o600


def _tighten_permissions(path: Path) -> None:
    try:
        current = path.stat().st_mode & 0o777
    except OSError as exc:
        raise StorageError(
            f"cannot inspect database file {path}",
            hint="check that the directory exists and is readable",
            context={"path": str(path)},
        ) from exc
    if os.name == "nt":
        # Windows uses ACLs, so only the file inspection above applies.
        return
    if current & 0o077:
        try:
            path.chmod(_PRIVATE_MODE)
        except OSError as exc:
            raise StorageError(
                f"cannot restrict permissions on {path}",
                hint="Rotessa refuses to keep care records in a world-readable file",
                context={"path": str(path)},
            ) from exc


class Database:
    """A single SQLite connection with the pragmas and transaction rules set."""

    def __init__(self, connection: sqlite3.Connection, path: Path | None) -> None:
        self._connection = connection
        self._path = path
        self._depth = 0

    @classmethod
    def open(
        cls,
        path: Path,
        *,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
        readonly: bool = False,
    ) -> Database:
        """Open the database at ``path``, creating it unless it is read-only.

        A read-only open is what a backup check uses: it can inspect a file it
        must not change, and it fails loudly rather than creating an empty
        database where the caller expected a real one.
        """
        if path.parent and not path.parent.exists():
            raise ConfigError(
                f"database directory does not exist: {path.parent}",
                hint="create the directory first, or point --db at an existing one",
                context={"path": str(path)},
            )
        existed = path.exists()
        if readonly:
            if not existed:
                raise ConfigError(
                    f"there is no database file at {path}",
                    context={"path": str(path)},
                )
            uri = f"file:{path}?mode=ro"
            connection = sqlite3.connect(
                uri, uri=True, isolation_level=None, detect_types=0, timeout=busy_timeout_ms / 1000
            )
        else:
            connection = sqlite3.connect(
                str(path),
                isolation_level=None,
                detect_types=0,
                timeout=busy_timeout_ms / 1000,
            )
        connection.row_factory = sqlite3.Row
        database = cls(connection, path)
        database._apply_pragmas(busy_timeout_ms)
        if not existed:
            try:
                path.chmod(_PRIVATE_MODE)
            except OSError as exc:
                connection.close()
                raise StorageError(
                    f"cannot restrict permissions on {path}",
                    context={"path": str(path)},
                ) from exc
        else:
            _tighten_permissions(path)
        return database

    @classmethod
    def memory(cls) -> Database:
        """An in-memory database, used by tests and by dry runs."""
        connection = sqlite3.connect(":memory:", isolation_level=None)
        connection.row_factory = sqlite3.Row
        database = cls(connection, None)
        database._apply_pragmas(DEFAULT_BUSY_TIMEOUT_MS)
        return database

    def _apply_pragmas(self, busy_timeout_ms: int) -> None:
        if busy_timeout_ms <= 0:
            raise ConfigError(
                "busy timeout must be a positive number of milliseconds",
                context={"busy_timeout_ms": str(busy_timeout_ms)},
            )
        cursor = self._connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        # PRAGMA does not accept bound parameters, so the value is narrowed to
        # an int above before it is formatted into the statement.
        cursor.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
        if self._path is not None:
            cursor.execute("PRAGMA journal_mode = WAL")
            cursor.execute("PRAGMA synchronous = FULL")
        cursor.close()

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def connection(self) -> sqlite3.Connection:
        return self._connection

    @property
    def in_transaction(self) -> bool:
        return self._depth > 0

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run a block inside one write transaction.

        The outermost block takes the write lock with ``BEGIN IMMEDIATE``; an
        inner block joins it. Any exception rolls the whole outermost block
        back, so a failed multi-row write leaves nothing behind.
        """
        outermost = self._depth == 0
        if outermost:
            try:
                self._connection.execute("BEGIN IMMEDIATE")
            except sqlite3.Error as exc:
                raise StorageError(
                    "could not start a write transaction",
                    hint="another process may be holding the database; retry shortly",
                    context={"reason": str(exc)},
                ) from exc
        self._depth += 1
        try:
            yield self._connection
        except BaseException:
            self._depth -= 1
            if outermost:
                self._connection.execute("ROLLBACK")
            raise
        else:
            self._depth -= 1
            if outermost:
                self._connection.execute("COMMIT")

    def execute(self, sql: str, parameters: tuple[object, ...] = ()) -> sqlite3.Cursor:
        try:
            return self._connection.execute(sql, parameters)
        except sqlite3.IntegrityError as exc:
            raise StorageError(
                "the database rejected the change",
                hint="a uniqueness or reference rule was violated",
                context={"reason": str(exc)},
            ) from exc
        except sqlite3.OperationalError as exc:
            missing = "no such table" in str(exc) or "no such column" in str(exc)
            if missing and self._needs_migration():
                raise StorageError(
                    "the database needs migrating",
                    hint="run: rotessa db migrate",
                    context={"path": str(self._path) if self._path else "in memory"},
                ) from exc
            if "no such table" in str(exc):
                raise StorageError(
                    "the database has not been set up",
                    hint="run: rotessa db init",
                    context={"path": str(self._path) if self._path else "in memory"},
                ) from exc
            raise StorageError(
                "the database could not run the statement",
                context={"reason": str(exc)},
            ) from exc

    def _needs_migration(self) -> bool:
        """Inspect the ledger without creating it or retrying a failed statement."""
        from rotessa.store.migrations import MIGRATIONS

        ledger = self._connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_migrations'"
        ).fetchone()
        if ledger is None:
            return False
        applied = {
            row[0] for row in self._connection.execute("SELECT version FROM schema_migrations")
        }
        return bool(applied) and any(step.version not in applied for step in MIGRATIONS)

    def query_all(self, sql: str, parameters: tuple[object, ...] = ()) -> list[sqlite3.Row]:
        return list(self.execute(sql, parameters).fetchall())

    def query_one(self, sql: str, parameters: tuple[object, ...] = ()) -> sqlite3.Row | None:
        row: sqlite3.Row | None = self.execute(sql, parameters).fetchone()
        return row

    def scalar(self, sql: str, parameters: tuple[object, ...] = ()) -> object:
        row = self.query_one(sql, parameters)
        if row is None:
            raise StorageError("query returned no row where one was required", context={"sql": sql})
        return row[0]

    def scalar_int(self, sql: str, parameters: tuple[object, ...] = ()) -> int:
        """A single integer result, refusing anything else."""
        value = self.scalar(sql, parameters)
        if isinstance(value, bool) or not isinstance(value, int):
            raise StorageError(
                "query did not return an integer",
                context={"sql": sql, "value": repr(value)},
            )
        return value

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
