"""Referential integrity, read from the database rather than assumed.

Every table declares its parents with a foreign key, so the database can answer for all of them
at once. A dangling reference cannot be created through the normal writes, which is exactly why
finding one is worth a line in the check an operator runs after a restore.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from rotessa.clock import FrozenClock
from rotessa.store import integrity as integrity_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))


def a_dangling_visit(database: Database) -> None:
    """A visit pointing at a client that is not there, written past the guard."""
    database.execute("PRAGMA foreign_keys = OFF")
    try:
        database.execute(
            "INSERT INTO visits (id, client_id, plan_visit_id, carer_id, visit_date, "
            "window_start_minute, window_end_minute, duration_minutes, task, required_skill, "
            "state, started_at, completed_at, minutes_delivered, outcome_note, created_at, "
            "updated_at) VALUES ('vis_orphan', 'cli_missing', NULL, NULL, '2026-03-02', 540, 600, "
            "60, 'personal care', NULL, 'planned', NULL, NULL, NULL, NULL, ?, ?)",
            (
                "2026-03-02T09:00:00Z",
                "2026-03-02T09:00:00Z",
            ),
        )
    finally:
        database.execute("PRAGMA foreign_keys = ON")


def test_a_healthy_desk_has_no_dangling_references(database, seeded):
    report = integrity_store.check_references(database)
    assert report.intact
    assert report.rows == ()
    assert report.describe() == "references: every declared reference has its parent"


def test_a_row_written_past_the_guard_is_found(database, seeded):
    a_dangling_visit(database)
    report = integrity_store.check_references(database)
    assert not report.intact
    assert report.by_table == {"visits": 1}
    assert report.rows[0].parent == "clients"
    assert "visits (1)" in report.describe()


def test_the_check_reports_the_table_that_holds_the_break(database, seeded):
    a_dangling_visit(database)
    report = integrity_store.check_references(database)
    assert {row.table for row in report.rows} == {"visits"}


def test_the_cli_check_says_the_references_are_intact(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    body = json_ok(capsys, "db", "check")
    assert body["references"] == {"dangling": 0, "by_table": {}}
    assert body["ok"] is True
    status, out, _ = run(capsys, "db", "check")
    assert status == 0
    assert "every declared reference has its parent" in out


def test_the_cli_check_fails_when_a_reference_dangles(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    database = Database.open(Path(desk))
    try:
        a_dangling_visit(database)
    finally:
        database.close()
    status, out, _ = run(capsys, "db", "check")
    assert status == 1
    assert "dangling" in out
    assert "PROBLEMS FOUND" in out
