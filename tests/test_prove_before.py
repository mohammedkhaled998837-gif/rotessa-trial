"""The proof helper refuses a proof it cannot stand behind.

A fail-before proof is only worth the import path behind it: with an editable
install, a test run inside an old worktree can load the new code and pass. These
tests hold the two judgements that keep that from being reported as proven.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from scripts.prove_before import imported_from, proof_is_valid, verdict


def test_a_module_from_the_worktree_is_a_valid_proof(tmp_path: Path) -> None:
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "__init__.py").write_text("", encoding="utf-8")

    assert proof_is_valid(str(src / "pkg" / "__init__.py"), src)


def test_a_module_from_the_working_tree_is_not_a_proof(tmp_path: Path) -> None:
    src = tmp_path / "worktree" / "src"
    src.mkdir(parents=True)

    assert not proof_is_valid("/workspace/rotessa/src/rotessa/__init__.py", src)


def test_a_module_from_a_sibling_path_is_not_a_proof(tmp_path: Path) -> None:
    src = tmp_path / "before" / "src"
    src.mkdir(parents=True)

    assert not proof_is_valid(str(tmp_path / "before-other" / "src" / "rotessa.py"), src)


def test_a_failing_run_proves_the_defect() -> None:
    assert verdict(1).startswith("proven")


def test_a_passing_run_proves_nothing() -> None:
    assert verdict(0).startswith("not proven")


def test_a_broken_run_is_not_trustworthy() -> None:
    assert verdict(4).startswith("not trustworthy")


def test_the_import_check_reports_the_path_it_loaded(tmp_path: Path) -> None:
    src = tmp_path / "src"
    package = src / "rotessa"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("__version__ = '0.0.0'\n", encoding="utf-8")

    imported = imported_from(sys.executable, cwd=tmp_path, src=src)

    assert imported == str(package / "__init__.py")


@pytest.mark.parametrize("code", [2, 3, 5])
def test_only_one_and_zero_are_conclusive(code: int) -> None:
    assert verdict(code).startswith("not trustworthy")
