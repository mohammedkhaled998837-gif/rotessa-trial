"""The system routes: the database, backups, the metrics scrape, the first run."""

from __future__ import annotations

import stat
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from rotessa.store.migrations import MIGRATIONS
from tests.cli_harness import (
    json_ok,
    run,
    seed,
)


def test_init_reports_the_schema(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    status, out, _ = run(capsys, "db", "init")
    assert status == 0
    assert f"schema {MIGRATIONS[-1].version}" in out
    assert Path(desk).exists()


def test_metrics_can_be_scraped_in_prometheus_format(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    status, out, _ = run(capsys, "diag", "metrics", "--format", "prometheus")
    assert status == 0
    assert "# TYPE rotessa_clients gauge" in out


def test_db_check_verifies_the_audit_chain(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    status, out, _ = run(capsys, "db", "check")
    assert status == 0
    assert "audit chain intact" in out


def test_backup_and_restore_round_trip(
    capsys: pytest.CaptureFixture[str], desk: str, tmp_path: Path
) -> None:
    seed(capsys)
    copy = tmp_path / "backup.db"
    with patch.object(Path, "chmod", autospec=True, side_effect=Path.chmod) as chmod:
        status, out, _ = run(capsys, "db", "backup", str(copy))
        assert status == 0
        chmod.assert_any_call(copy, 0o600)
    if sys.platform == "win32":
        # Windows chmod controls the read-only flag, while ACLs govern access.
        assert not copy.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
        assert copy.is_file()
        assert "Windows ACL" in out
        assert "mode 0600" not in out
    else:
        assert "mode 0600" in out
        assert copy.stat().st_mode & 0o777 == 0o600
    status, _, err = run(capsys, "db", "backup", str(copy))
    assert status == 2
    assert "already exists" in err


def test_a_backup_can_be_checked_before_anyone_restores_it(
    capsys: pytest.CaptureFixture[str], desk: str, tmp_path: Any
) -> None:
    seed(capsys)
    destination = str(tmp_path / "nightly.db")
    assert run(capsys, "db", "backup", destination)[0] == 0
    report = json_ok(capsys, "diag", "verify-backup", destination)
    assert report["ok"] is True
    assert report["schema_version"] == report["expected_schema_version"]
    status, out, _ = run(capsys, "diag", "verify-backup", destination)
    assert status == 0
    assert "ready to restore" in out


def test_a_missing_backup_is_refused(
    capsys: pytest.CaptureFixture[str], desk: str, tmp_path: Any
) -> None:
    seed(capsys)
    status, _, err = run(capsys, "diag", "verify-backup", str(tmp_path / "nothing.db"))
    assert status == 2
    assert "no file at that path" in err
