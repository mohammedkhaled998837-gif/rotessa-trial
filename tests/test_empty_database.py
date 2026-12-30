"""A database nobody has set up says so.

An empty file, or one from another program, answers every question with "no such table". The
operator needs the command that sets it up, not the SQL that failed.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from rotessa.clock import FrozenClock
from rotessa.errors import StorageError
from rotessa.store.database import Database
from tests.cli_harness import run

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))


def test_reading_an_empty_file_asks_for_db_init(tmp_path: Path):
    path = tmp_path / "desk.db"
    database = Database.open(path)
    try:
        with pytest.raises(StorageError) as caught:
            database.query_all("SELECT * FROM clients")
    finally:
        database.close()
    assert "run: rotessa db init" in (caught.value.hint or "")


def test_the_cli_says_it_instead_of_crashing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "desk.db"
    path.write_bytes(b"")
    monkeypatch.setenv("ROTESSA_DB", str(path))
    status, _, err = run(capsys, "client", "list")
    assert status != 0
    assert "db init" in err


def test_a_set_up_database_is_read_normally(database, seeded):
    assert database.query_all("SELECT * FROM clients") != []
