"""The documents and entry points that carry the rules, held to their contents.

A guard file is one people act on: the operations guide somebody follows at 2am,
the README somebody installs from, the Makefile somebody releases with, the CI
workflow that decides what blocks a merge. They rot quietly, because a file that
loses a section still exists. Each file below is listed with the anchors it must
keep, so losing one is a red gate rather than a discovery.
"""

from __future__ import annotations

from pathlib import Path

import pytest

REPO = Path()

#: Each guard file, with the text that has to still be in it.
GUARDS: dict[str, tuple[str, ...]] = {
    "README.md": (
        "## Quick start",
        "rotessa training add",
        "## Development",
    ),
    "docs/operations.md": (
        "## Every command",
        "### invoice",
        "### rota",
        "rotessa invoice settle",
        "rotessa invoice dispute",
    ),
    "CONTRIBUTING.md": (
        "make release VERSION=",
        "ruff check --select S src",
    ),
    "Makefile": (
        "release:",
        "test:",
        "lint:",
    ),
    ".github/workflows/ci.yml": (
        "pytest",
        "ruff check",
        "mypy",
        "continue-on-error: true",
    ),
    "CHANGELOG.md": ("## [Unreleased]",),
    "scripts/release.py": (
        "def main(",
        "--dry-run",
    ),
}


@pytest.mark.parametrize("name", sorted(GUARDS))
def test_the_guard_file_is_still_there(name: str) -> None:
    assert (REPO / name).is_file(), f"{name} is a guard file and is missing"


@pytest.mark.parametrize(("name", "anchors"), sorted(GUARDS.items()))
def test_the_guard_file_still_says_what_it_has_to(name: str, anchors: tuple[str, ...]) -> None:
    text = (REPO / name).read_text(encoding="utf-8")

    lost = [anchor for anchor in anchors if anchor not in text]

    assert not lost, f"{name} no longer contains: {lost}"


def test_every_documented_group_is_in_the_command_index() -> None:
    """The index is what the surface test reads, so a missing group hides commands."""
    from rotessa.cli.parser import build_parser

    index = (REPO / "docs/operations.md").read_text(encoding="utf-8")
    parser = build_parser()
    subparsers = parser._subparsers
    assert subparsers is not None
    assert subparsers._group_actions is not None
    groups = [name for action in subparsers._group_actions for name in (action.choices or {})]

    missing = sorted(group for group in groups if f"### {group}" not in index)

    assert not missing, f"groups with no index section: {missing}"


def test_the_render_package_exports_formatters_not_modules() -> None:
    """A package that binds a module over its own function breaks every caller.

    ``render.money`` is the formatter every command prints amounts with. Importing
    ``rotessa.cli.render.money`` used to bind the module of that name over it, so
    every command that formatted an amount crashed with "module object is not
    callable". The module now has a different name, and this holds the boundary.
    """
    import types

    from rotessa.cli import render

    for name in render.__all__:
        exported = getattr(render, name)
        assert not isinstance(exported, types.ModuleType), f"{name} is a module, not a formatter"


def test_the_amount_formatter_still_formats() -> None:
    from rotessa.cli.render import money

    assert money(1234) == "12.34"
