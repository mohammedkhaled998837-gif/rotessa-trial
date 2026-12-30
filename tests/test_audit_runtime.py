"""The audit asks about the runtime set, not the toolchain.

A red build that can never go green stops being read. The audit therefore covers
what a user installs - the package's own requirements, extras stripped - and the
development toolchain is out of scope by construction.
"""

from __future__ import annotations

from pathlib import Path

from scripts.audit_runtime import (
    declared_by,
    runtime_requirements,
    write_requirements,
)


def test_an_extra_is_not_part_of_the_runtime_set() -> None:
    declared = [
        'sentry-sdk>=2.19.0; extra == "sentry"',
        "structlog>=25.1.0",
    ]

    assert runtime_requirements(declared) == ["structlog>=25.1.0"]


def test_the_marker_is_dropped_and_the_version_kept() -> None:
    declared = ['typing-extensions>=4.0; python_version < "3.11"']

    assert runtime_requirements(declared) == ["typing-extensions>=4.0"]


def test_a_repeated_requirement_appears_once() -> None:
    declared = ["structlog>=25.1.0", "structlog>=25.1.0"]

    assert runtime_requirements(declared) == ["structlog>=25.1.0"]


def test_the_development_toolchain_is_never_listed() -> None:
    declared = declared_by("rotessa")
    if not declared:
        return
    runtime = runtime_requirements(declared)

    for tool in ("pytest", "ruff", "mypy", "pylint", "vulture", "codespell", "pip-audit"):
        assert not any(line.startswith(tool) for line in runtime), tool


def test_the_runtime_set_is_written_as_a_requirement_file(tmp_path: Path) -> None:
    path = write_requirements(["structlog>=25.1.0"], tmp_path / "runtime.txt")

    assert path.read_text(encoding="utf-8") == "structlog>=25.1.0\n"


def test_an_unknown_package_declares_nothing() -> None:
    assert declared_by("rotessa-does-not-exist") == []
