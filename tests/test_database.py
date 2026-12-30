"""The database wrapper: permissions, transaction nesting, and failure rollback."""

from __future__ import annotations

import sqlite3
import stat
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from rotessa.errors import ConfigError, StorageError
from rotessa.store.database import Database


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "rotessa.db"


def test_new_database_file_is_private(db_path: Path) -> None:
    with patch.object(Path, "chmod", autospec=True, side_effect=Path.chmod) as chmod:
        with Database.open(db_path) as database:
            database.execute("CREATE TABLE t (x INTEGER)")
        chmod.assert_any_call(db_path, 0o600)
    if sys.platform == "win32":
        # Windows chmod controls the read-only flag, while ACLs govern access.
        assert not db_path.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
        assert db_path.is_file()
    else:
        assert db_path.stat().st_mode & 0o777 == 0o600


def test_existing_world_readable_database_is_tightened(db_path: Path) -> None:
    sqlite3.connect(str(db_path)).close()
    db_path.chmod(0o644)
    before = db_path.stat().st_mode
    with Database.open(db_path):
        pass
    if sys.platform == "win32":
        # Existing files keep their Windows permissions, with no POSIX tightening.
        assert db_path.stat().st_mode == before
    else:
        assert db_path.stat().st_mode & 0o777 == 0o600


def test_open_refuses_a_missing_directory(tmp_path: Path) -> None:
    with pytest.raises(ConfigError) as caught:
        Database.open(tmp_path / "missing" / "rotessa.db")
    assert "directory does not exist" in caught.value.message


def test_foreign_keys_are_enforced(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE parent (id TEXT PRIMARY KEY)")
        database.execute("CREATE TABLE child (id TEXT PRIMARY KEY, parent_id TEXT NOT NULL)")
        database.execute(
            "CREATE TABLE child_ref (id TEXT PRIMARY KEY, "
            "parent_id TEXT NOT NULL REFERENCES parent(id))"
        )
        with pytest.raises(StorageError):
            database.execute("INSERT INTO child_ref VALUES ('c1', 'nope')")


def test_transaction_commits_on_success(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE t (x INTEGER)")
        with database.transaction() as connection:
            connection.execute("INSERT INTO t VALUES (1)")
    with Database.open(db_path) as database:
        assert database.scalar("SELECT count(*) FROM t") == 1


def test_transaction_rolls_back_every_row_on_failure(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE t (x INTEGER)")
        with pytest.raises(RuntimeError):
            with database.transaction() as connection:
                connection.execute("INSERT INTO t VALUES (1)")
                connection.execute("INSERT INTO t VALUES (2)")
                raise RuntimeError("boom")
        assert database.scalar("SELECT count(*) FROM t") == 0


def test_nested_transaction_joins_the_outer_one(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE t (x INTEGER)")
        with database.transaction() as outer:
            outer.execute("INSERT INTO t VALUES (1)")
            with database.transaction() as inner:
                assert database.in_transaction
                inner.execute("INSERT INTO t VALUES (2)")
            assert database.in_transaction
        assert database.scalar("SELECT count(*) FROM t") == 2


def test_inner_failure_rolls_back_the_outer_transaction(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE t (x INTEGER)")
        with pytest.raises(RuntimeError):
            with database.transaction() as outer:
                outer.execute("INSERT INTO t VALUES (1)")
                with database.transaction():
                    raise RuntimeError("inner boom")
        assert database.scalar("SELECT count(*) FROM t") == 0
        assert not database.in_transaction


def test_integrity_failures_surface_as_storage_errors(db_path: Path) -> None:
    with Database.open(db_path) as database:
        database.execute("CREATE TABLE t (x INTEGER PRIMARY KEY)")
        database.execute("INSERT INTO t VALUES (1)")
        with pytest.raises(StorageError) as caught:
            database.execute("INSERT INTO t VALUES (1)")
        assert caught.value.context["reason"]


def test_unusable_sql_surfaces_as_a_storage_error(db_path: Path) -> None:
    with Database.open(db_path) as database:
        with pytest.raises(StorageError):
            database.execute("SELECT * FROM missing_table")


def test_busy_timeout_must_be_positive(db_path: Path) -> None:
    with pytest.raises(ConfigError):
        Database.open(db_path, busy_timeout_ms=0)


def test_memory_database_needs_no_path() -> None:
    with Database.memory() as database:
        database.execute("CREATE TABLE t (x INTEGER)")
        assert database.path is None


def test_scalar_requires_a_row(db_path: Path) -> None:
    with Database.open(db_path) as database:
        with pytest.raises(StorageError):
            database.scalar("SELECT 1 WHERE 0")


def test_an_unknown_column_is_refused_rather_than_interpolated() -> None:
    """The reason the security scan's one skip is safe.

    Every query in the store interpolates column names that come from a fixed
    allowlist. This proves the allowlist is what decides: a name outside it is
    an error, never a fragment of SQL.
    """
    from rotessa.errors import InputError
    from rotessa.store.sql import checked_columns

    allowed = frozenset({"name", "status"})
    assert checked_columns({"name": "Ada"}, allowed) == ("name",)
    with pytest.raises(InputError):
        checked_columns({"name": "Ada", "id = 1 OR 1": "x"}, allowed)
