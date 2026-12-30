"""Guards against internal notes and caches reaching the tracked tree."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_NAMES = {
    "STATE.md",
    "TODO.md",
    "PLAN.md",
    "NOTES.md",
    "SCRATCH.md",
    "JOURNAL.md",
    "PROGRESS.md",
}

FORBIDDEN_SUFFIXES = {".log", ".sqlite", ".sqlite3", ".db", ".pyc", ".swp", ".coverage"}

FORBIDDEN_PARTS = {
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "htmlcov",
    ".hypothesis",
    "node_modules",
}


def tracked_files() -> list[str]:
    git = shutil.which("git")
    assert git is not None, "git is required to inspect the tracked tree"
    result = subprocess.run(
        [git, "ls-files"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_no_internal_notes_are_tracked() -> None:
    offenders = [p for p in tracked_files() if Path(p).name in FORBIDDEN_NAMES]
    assert offenders == []


def test_no_caches_or_artifacts_are_tracked() -> None:
    offenders = [
        p
        for p in tracked_files()
        if Path(p).suffix in FORBIDDEN_SUFFIXES or FORBIDDEN_PARTS & set(Path(p).parts)
    ]
    assert offenders == []


def test_no_environment_files_are_tracked() -> None:
    offenders = [
        p for p in tracked_files() if Path(p).name.startswith(".env") and p != ".env.example"
    ]
    assert offenders == []
