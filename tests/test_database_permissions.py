"""The database file is kept private, on the systems that have a private bit.

On POSIX the file's mode is the control, so a database left world-readable is tightened and a
file that cannot be tightened is refused. Windows has no POSIX mode bits: every file reads back
as world-accessible, so the same check there would refuse every database the program is asked to
open. The check is skipped on Windows and the file's own ACL is the control instead.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from rotessa.errors import StorageError
from rotessa.store import database as database_module


def test_a_world_readable_file_is_tightened(tmp_path: Path):
    path = tmp_path / "desk.db"
    path.write_bytes(b"")
    path.chmod(0o644)
    database_module._tighten_permissions(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_a_private_file_is_left_alone(tmp_path: Path):
    path = tmp_path / "desk.db"
    path.write_bytes(b"")
    path.chmod(0o600)
    database_module._tighten_permissions(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_the_check_is_skipped_on_windows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    path = tmp_path / "desk.db"
    path.write_bytes(b"")
    path.chmod(0o644)
    monkeypatch.setattr(os, "name", "nt")
    database_module._tighten_permissions(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o644


def test_a_missing_file_is_refused(tmp_path: Path):
    with pytest.raises(StorageError):
        database_module._tighten_permissions(tmp_path / "not-there.db")
