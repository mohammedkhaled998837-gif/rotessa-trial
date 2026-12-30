"""Prove that a test fails on the tree before a fix, and prove the proof is real.

An editable install points at the working tree, so running a test inside an old
worktree can quietly test the new code: the test passes, the proof is empty, and
a defect is recorded as proven when nothing was proven. This makes the failure
the evidence and the import path the witness.

    python scripts/prove_before.py --tag v0.47.0 --test tests/test_disputes.py

It creates a detached worktree at the tag, copies the test file into it, runs the
import check with ``PYTHONPATH`` pointing at that worktree, and refuses to call
anything proven unless the module really came from there. Exit status 0 means the
proof was made, 1 means the test passed on the old tree (nothing proven), and 2
means the run was not trustworthy.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PACKAGE = "rotessa"
DEFAULT_ROOT = Path(tempfile.gettempdir()) / "prove-before"


def proof_is_valid(imported: str, src: Path) -> bool:
    """Whether the module that answered really came from the worktree."""
    return Path(imported).resolve().is_relative_to(src.resolve())


def verdict(exit_code: int) -> str:
    """What a pytest exit status means for a proof."""
    if exit_code == 0:
        return "not proven: the test passed on the tree before the fix"
    if exit_code == 1:
        return "proven: the test failed on the tree before the fix"
    return "not trustworthy: the run itself broke"


def run(command: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> int:
    finished = subprocess.run(command, cwd=cwd, env=env, check=False)
    return finished.returncode


def imported_from(python: str, *, cwd: Path, src: Path) -> str:
    """The file the package resolves to with this worktree on the path."""
    env = {**os.environ, "PYTHONPATH": str(src)}
    finished = subprocess.run(
        [python, "-c", f"import {PACKAGE}; print({PACKAGE}.__file__)"],
        cwd=cwd,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    return finished.stdout.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, help="the commit or tag to prove against")
    parser.add_argument("--test", required=True, help="the test file to run, relative to the repo")
    parser.add_argument("--root", default=str(DEFAULT_ROOT), help="where the worktree is made")
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument("--keep", action="store_true", help="leave the worktree in place")
    args = parser.parse_args(argv)

    repo = Path.cwd()
    test = Path(args.test)
    worktree = Path(args.root) / f"{args.tag}-{test.stem}"
    if worktree.exists():
        shutil.rmtree(worktree)
    worktree.parent.mkdir(parents=True, exist_ok=True)
    if run(["git", "worktree", "add", "--detach", str(worktree), args.tag], cwd=repo) != 0:
        print("could not create the worktree", file=sys.stderr)
        return 2
    try:
        target = worktree / test
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo / test, target)
        src = worktree / "src"
        imported = imported_from(args.python, cwd=worktree, src=src)
        print(f"{PACKAGE} imported from {imported}")
        if not proof_is_valid(imported, src):
            print("refusing the proof: the package did not come from the worktree", file=sys.stderr)
            return 2
        env = {**os.environ, "PYTHONPATH": str(src)}
        code = run(
            [args.python, "-m", "pytest", "-q", str(test), "-p", "no:cacheprovider"],
            cwd=worktree,
            env=env,
        )
        print(verdict(code))
        return 0 if code == 1 else 1 if code == 0 else 2
    finally:
        if not args.keep:
            run(["git", "worktree", "remove", "--force", str(worktree)], cwd=repo)


if __name__ == "__main__":
    raise SystemExit(main())
