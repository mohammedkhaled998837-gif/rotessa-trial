#!/usr/bin/env python3
"""Hold the files no Python linter reads to the rules in .editorconfig.

ruff formats the Python and ruff check lints it; nothing checks the Markdown,
the workflows, the CSVs or the shell scripts, which is where trailing whitespace
and a missing final newline actually accumulate. This reads the handful of
``.editorconfig`` rules that matter for text files and fails on a violation, so
the contract in that file is enforced rather than aspirational.

Only the rules this repository sets are understood, and an unknown rule is
ignored rather than guessed at: a checker that pretends to implement the whole
spec would be a checker nobody trusts.
"""

from __future__ import annotations

import fnmatch
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".editorconfig"
SKIP_DIRS = {".git", ".venv", "__pycache__", "node_modules", ".mypy_cache", ".ruff_cache"}


@dataclass(frozen=True, slots=True)
class Rule:
    """The settings one section of the config applies to a set of files."""

    pattern: str
    insert_final_newline: bool
    trim_trailing_whitespace: bool


def read_rules(text: str) -> list[Rule]:
    """Parse the sections this checker understands, in the order they appear."""
    rules: list[Rule] = []
    pattern = ""
    settings: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            if pattern:
                rules.append(_rule(pattern, settings))
            pattern = line[1:-1]
            settings = {}
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            settings[key.strip().lower()] = value.strip().lower()
    if pattern:
        rules.append(_rule(pattern, settings))
    return rules


def _rule(pattern: str, settings: dict[str, str]) -> Rule:
    return Rule(
        pattern=pattern,
        insert_final_newline=settings.get("insert_final_newline", "true") == "true",
        trim_trailing_whitespace=settings.get("trim_trailing_whitespace", "true") == "true",
    )


def expand(pattern: str) -> list[str]:
    """``*.{md,markdown}`` as the two globs it stands for.

    A brace group is part of the editorconfig pattern language and not of
    fnmatch, so a section written that way would otherwise match nothing and the
    rule would look enforced while doing nothing.
    """
    start = pattern.find("{")
    end = pattern.find("}", start + 1)
    if start < 0 or end < 0:
        return [pattern]
    head, body, tail = pattern[:start], pattern[start + 1 : end], pattern[end + 1 :]
    expanded: list[str] = []
    for choice in body.split(","):
        expanded.extend(expand(head + choice.strip() + tail))
    return expanded


def applies(pattern: str, path: Path, root: Path) -> bool:
    """Whether a section's glob covers a file, matched on its repository path."""
    relative = path.relative_to(root).as_posix()
    return any(
        fnmatch.fnmatch(relative, glob) or fnmatch.fnmatch(path.name, glob)
        for glob in expand(pattern)
    )


def rule_for(rules: list[Rule], path: Path, root: Path) -> Rule | None:
    """The last section that names this file, which is how editorconfig resolves."""
    chosen: Rule | None = None
    for rule in rules:
        if applies(rule.pattern, path, root):
            chosen = rule
    return chosen


def violations(path: Path, rule: Rule) -> list[str]:
    """Every way one file breaks its rule, as human-readable lines."""
    text = path.read_text(encoding="utf-8")
    problems: list[str] = []
    if rule.trim_trailing_whitespace:
        for number, line in enumerate(text.splitlines(), start=1):
            if line != line.rstrip():
                problems.append(f"{path}:{number}: trailing whitespace")
    if rule.insert_final_newline and text and not text.endswith("\n"):
        problems.append(f"{path}: missing a final newline")
    return problems


def tracked_files(root: Path) -> list[Path]:
    """Every text file git tracks, which is what "the repository" means.

    A walk of the directory also finds whatever the last test run left behind - a pytest cache,
    a scratch database, a build directory - and fails the contract over files nobody committed.
    That is why a clean checkout passes and a working one does not.
    """
    listed = _git_files(root)
    if listed:
        return listed
    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix in {
            ".md",
            ".yml",
            ".yaml",
            ".toml",
            ".csv",
            ".sh",
            ".py",
        }:
            files.append(path)
    return sorted(files)


def _git_files(root: Path) -> list[Path]:
    """The files git tracks, or an empty list when this is not a git checkout."""
    import subprocess

    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z"],
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0 or not result.stdout:
        return []
    suffixes = {".md", ".yml", ".yaml", ".toml", ".csv", ".sh", ".py"}
    return sorted(
        root / name
        for name in result.stdout.split("\0")
        if name and Path(name).suffix in suffixes and (root / name).is_file()
    )


def main() -> int:
    rules = read_rules(CONFIG.read_text(encoding="utf-8"))
    if not rules:
        print("no rules in .editorconfig, so nothing was checked", file=sys.stderr)
        return 1
    found: list[str] = []
    for path in tracked_files(ROOT):
        rule = rule_for(rules, path, ROOT)
        if rule is None:
            continue
        try:
            found.extend(violations(path, rule))
        except UnicodeDecodeError:
            continue
    for problem in found:
        print(problem)
    print(f"{len(found)} violation(s) against .editorconfig")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
