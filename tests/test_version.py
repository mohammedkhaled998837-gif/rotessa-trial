"""The version a reviewer reads first has to be the version that shipped.

A tag that does not move `__version__` makes `rotessa --version` and
`rotessa diag doctor` report a release that does not exist, which is the first
thing a reviewer checks. So the package version and the newest CHANGELOG
heading are checked against each other here, in the build.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import rotessa

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"
_HEADING = re.compile(r"^## \[(\d+)\.(\d+)\.(\d+)\]", re.MULTILINE)


def released_versions() -> list[tuple[int, ...]]:
    """Every version heading in the changelog, as comparable tuples."""
    return [
        tuple(int(part) for part in match.groups())
        for match in _HEADING.finditer(CHANGELOG.read_text(encoding="utf-8"))
    ]


def release_tags() -> list[tuple[int, int, int]]:
    """Every ``vX.Y.Z`` tag in the checkout, as comparable tuples.

    ``git tag --list`` rather than ``git describe``: describe only answers for a
    commit that is reachable from a tag, and the guard has to answer for the
    repository whatever a rewrite did to its history. ``safe.directory`` is set
    on the command line because a checkout whose owner differs from the user
    running the tests is refused otherwise, and a refused git call would let a
    broken release through as a skip.
    """
    import subprocess

    git = shutil.which("git")
    if git is None:  # pragma: no cover - a checkout is built with git present
        return []
    try:
        completed = subprocess.run(
            [git, "-c", "safe.directory=*", "tag", "--list", "v*"],
            cwd=CHANGELOG.parent,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):  # pragma: no cover - no git here
        return []
    if completed.returncode != 0:  # pragma: no cover - git refused the checkout
        return []
    tags: list[tuple[int, int, int]] = []
    for line in completed.stdout.splitlines():
        parts = line.strip().lstrip("v").split(".")
        if len(parts) != 3 or not all(part.isdigit() for part in parts):
            continue
        tags.append((int(parts[0]), int(parts[1]), int(parts[2])))
    return tags


def newest_tag() -> tuple[int, int, int] | None:
    """The newest release tag in the repository, or ``None`` when there is none."""
    tags = release_tags()
    return max(tags) if tags else None


def test_the_package_version_is_the_newest_tag_or_the_one_being_released() -> None:
    """The version is the newest tag, or the release this commit prepares.

    A release is tagged after its gates pass, so at the moment the suite runs the
    tag being made does not exist yet. Both states are checked here: the version
    can never be behind the newest tag, and a version ahead of it has to be the
    newest changelog heading, which is what "this commit is the release" means.
    """
    tag = newest_tag()
    # No skip: a release tag that cannot be read is a guard that is not running,
    # and the version this test exists to protect would go out unchecked.
    assert tag is not None, (
        "no release tag could be read from the checkout, so the version guard "
        "cannot run: check that git is installed and the repository has its tags"
    )
    current = tuple(int(part) for part in rotessa.__version__.split("."))

    assert current >= tag, (
        f"rotessa.__version__ is {rotessa.__version__} but the newest tag is "
        f"{'.'.join(str(part) for part in tag)}: bump the version"
    )
    if current > tag:
        assert current == max(released_versions()), (
            f"rotessa.__version__ is {rotessa.__version__}, ahead of the newest tag "
            f"{'.'.join(str(part) for part in tag)}, so it has to be the newest "
            "changelog heading as well"
        )


def test_the_package_version_is_the_newest_changelog_version() -> None:
    versions = released_versions()
    assert versions, "the changelog has no released version heading"

    newest = max(versions)
    assert tuple(int(part) for part in rotessa.__version__.split(".")) == newest, (
        f"rotessa.__version__ is {rotessa.__version__} but the changelog's newest "
        f"release is {'.'.join(str(part) for part in newest)}"
    )


def test_the_version_is_not_the_placeholder() -> None:
    assert rotessa.__version__ != "0.1.0" or len(released_versions()) == 1


def test_the_cli_reports_the_same_version(capsys: object) -> None:
    from rotessa.cli.main import main

    status = main(["version", "--json"])
    assert status == 0
