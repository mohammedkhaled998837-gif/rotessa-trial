"""A green fresh-install result has to describe the code being tagged.

The gate is only worth what its refusals are worth: an environment built for an
older commit, an environment that has since been deleted, and no environment at
all each have to stop the tag rather than pass it on a stale record.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent.parent / "tools" / "fresh_install.py"


def load_tool():
    spec = importlib.util.spec_from_file_location("rotessa_fresh_install", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool():
    return load_tool()


def record(tool, tmp_path: Path, **fields) -> Path:
    """Write an install record where the tool looks for it."""
    path = tmp_path / "fresh-install.json"
    path.write_text(json.dumps(fields) + "\n", encoding="utf-8")
    return path


def test_without_a_record_the_check_refuses(tool, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(tool, "RECORD", tmp_path / "nothing.json")
    monkeypatch.setattr(tool, "head", lambda: "aaaa")

    assert tool.verify() == 2


def test_a_record_for_another_commit_is_refused(tool, tmp_path: Path, monkeypatch) -> None:
    path = record(tool, tmp_path, head="bbbb", environment=str(tmp_path / "env"))
    (tmp_path / "env" / "bin").mkdir(parents=True)
    (tmp_path / "env" / "bin" / "python").write_text("", encoding="utf-8")
    monkeypatch.setattr(tool, "RECORD", path)
    monkeypatch.setattr(tool, "head", lambda: "aaaa")

    assert tool.verify() == 2


def test_a_record_whose_environment_is_gone_is_refused(tool, tmp_path: Path, monkeypatch) -> None:
    path = record(tool, tmp_path, head="aaaa", environment=str(tmp_path / "deleted"))
    monkeypatch.setattr(tool, "RECORD", path)
    monkeypatch.setattr(tool, "head", lambda: "aaaa")

    assert tool.verify() == 2


def test_the_suite_runs_in_the_recorded_interpreter(tool, tmp_path: Path, monkeypatch) -> None:
    environment = tmp_path / "env"
    (environment / "bin").mkdir(parents=True)
    python = environment / "bin" / "python"
    python.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        tool, "RECORD", record(tool, tmp_path, head="aaaa", environment=str(environment))
    )
    monkeypatch.setattr(tool, "head", lambda: "aaaa")
    asked: list[list[str]] = []

    def fake_run(command, cwd=None):
        asked.append(list(command))
        return 0, "810 passed"

    monkeypatch.setattr(tool, "run", fake_run)

    assert tool.verify() == 0
    assert asked == [[str(python), "-m", "pytest", "-q", "-p", "no:cacheprovider"]]


def test_a_red_suite_is_the_status_the_gate_sees(tool, tmp_path: Path, monkeypatch) -> None:
    environment = tmp_path / "env"
    (environment / "bin").mkdir(parents=True)
    (environment / "bin" / "python").write_text("", encoding="utf-8")
    monkeypatch.setattr(
        tool, "RECORD", record(tool, tmp_path, head="aaaa", environment=str(environment))
    )
    monkeypatch.setattr(tool, "head", lambda: "aaaa")
    monkeypatch.setattr(tool, "run", lambda *_, **__: (1, "1 failed"))

    assert tool.verify() == 1
