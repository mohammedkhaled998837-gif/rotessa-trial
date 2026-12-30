"""Every requirement the package ships is a range, not a floor.

A floor alone is a promise about the day it was written: months later a clean
install picks up the next major version of a library and the suite that passed
on the release machine fails on a machine that did nothing wrong. The extras are
the ones that bite, because they are the ones nobody installs until they do.
"""

from __future__ import annotations

import re
from pathlib import Path

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def list_block(text: str, key: str) -> str:
    """The body of one TOML array assigned to ``key``, however it is laid out."""
    match = re.search(rf"^{key}\s*=\s*\[(.*?)\]", text, re.MULTILINE | re.DOTALL)
    return match.group(1) if match else ""


def quoted(body: str) -> list[str]:
    """The requirement strings in one array body."""
    return re.findall(r'"([^"]+)"', body)


def declared() -> list[tuple[str, str]]:
    """Every requirement the package declares, with the extra it came from."""
    text = PYPROJECT.read_text(encoding="utf-8")
    found = [("runtime", name) for name in quoted(list_block(text, "dependencies"))]
    extras = re.search(
        r"^\[project\.optional-dependencies\]$(.*?)(?=^\[)", text, re.MULTILINE | re.DOTALL
    )
    body = extras.group(1) if extras else ""
    for extra in re.findall(r"^(\w[\w-]*)\s*=\s*\[", body, re.MULTILINE):
        found.extend((extra, item) for item in quoted(list_block(body, extra)))
    return found


def bounded(requirement: str) -> bool:
    """Whether a requirement names a range rather than a single floor."""
    return bool(re.search(r">=?\s*\d", requirement) and re.search(r"<\s*\d", requirement))


def test_every_declared_requirement_has_a_lower_and_an_upper_bound() -> None:
    requirements = declared()

    assert requirements, "the project declares no requirements at all"
    unbounded = [f"{table}: {name}" for table, name in requirements if not bounded(name)]

    assert not unbounded, f"requirements with no upper bound: {unbounded}"


def test_the_optional_extras_are_read_and_not_silently_skipped() -> None:
    tables = {table for table, _ in declared()}

    assert "sentry" in tables, "the sentry extra was not read"
    assert "dev" in tables, "the dev extra was not read"
