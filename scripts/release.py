#!/usr/bin/env python3
"""The only way a tag is made in this repository.

A tag is a promise that the tree it points at passed everything, so the promise
is made by a program that checks rather than by a person who remembers. It
refuses on four grounds, in the order they are cheap to check:

* the tree has changes that are not committed;
* the package version and the newest CHANGELOG heading are not the version asked
  for, so the release notes and the code would disagree;
* the tag already exists: a published tag is never moved, deleted or re-created,
  because somebody may already have built on it;
* a gate is red: the suite, the linter, the formatter, the type checker or the
  security rules.

``--dry-run`` runs every check and stops before writing the tag, which is what a
release candidate is checked with.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = Path("src/rotessa/__init__.py")
CHANGELOG = Path("CHANGELOG.md")
VERSION_PATTERN = re.compile(r'^__version__ = "(\d+\.\d+\.\d+)"$', re.MULTILINE)
HEADING_PATTERN = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)

#: Where the result of a check run is kept. Inside ``.git`` so that writing it can
#: never dirty the tree it is a claim about.
CHECK_FILE = Path(".git") / "release-check.json"

#: How long a check result may stand before it is asked for again.
CHECK_LIFETIME = timedelta(minutes=30)

#: Every gate that has to be green before a tag, in the order they run.
#: How many windows the fresh-install suite is run in.
#:
#: The suite grew past what one window can hold, and a gate that fails on timing
#: is a gate people learn to ignore. Eight windows keep every one of them well
#: inside the limit on a slower machine.
FRESH_INSTALL_SHARDS = 8


def fresh_install_gates() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The fresh-install gate, split across windows, one gate per window."""
    return tuple(
        (
            f"fresh install {shard}/{FRESH_INSTALL_SHARDS}",
            (
                "python",
                "tools/fresh_install.py",
                "--verify",
                "--shard",
                f"{shard}/{FRESH_INSTALL_SHARDS}",
            ),
        )
        for shard in range(1, FRESH_INSTALL_SHARDS + 1)
    )


GATES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tests", ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider")),
    ("lint", ("ruff", "check", ".")),
    ("format", ("ruff", "format", "--check", ".")),
    # The configuration names both trees, so the gate checks the source and the tests
    # together: a wrong argument in a test is a test that will fail on the day it runs.
    ("types", ("mypy",)),
    ("security", ("ruff", "check", "--select", "S", "src")),
    # The steps CI runs that can run here too. A gate that can fail a pull request
    # and pass a tag is a contradiction, and the two lists are compared by a test.
    ("pylint", ("pylint", "--errors-only", "src/rotessa")),
    ("dead code", ("vulture",)),
    (
        "spelling",
        ("codespell", "src", "tests", "docs", "README.md", "CHANGELOG.md", "CONTRIBUTING.md"),
    ),
    ("editor contract", ("python", "tools/editorconfig_check.py")),
    # The two checks CI runs that the suite cannot see: a day of work on an empty database, and
    # every report asked a question on a database bigger than any page.
    ("a day of work", ("python", "scripts/workday.py", "--quiet")),
    ("scale check", ("python", "scripts/scale_check.py", "--quiet")),
    ("customer filters", ("python", "scripts/customer_filter_check.py", "--quiet")),
    # An empty environment is the only honest test of what a user gets: the
    # development one already holds every dependency at the version it was built
    # with. ``--prepare`` builds it for the commit that is checked out, and these
    # refuse a record made for another commit. Two windows, because the whole
    # suite in a fresh environment outgrew one: the same tests, run twice.
    *fresh_install_gates(),
    (
        "coverage",
        ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--cov", "--cov-fail-under=82"),
    ),
)

#: The CI steps that cannot run in a release environment, with why. They are
#: listed so the comparison with the workflow is explicit rather than a gap.
ENVIRONMENT_GATES: dict[str, str] = {
    "dependency audit": "needs the network and the locked export",
    "container build and smoke test": "needs a docker daemon",
    "health endpoint answers": "needs a running container",
}

Runner = Callable[[Sequence[str]], tuple[int, str]]


class ReleaseError(Exception):
    """A release that must not be tagged, with the reason a person can act on."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def shell(command: Sequence[str]) -> tuple[int, str]:
    """Run one command in the repository and return its status and output."""
    completed = subprocess.run(list(command), cwd=ROOT, capture_output=True, text=True, check=False)
    return completed.returncode, (completed.stdout + completed.stderr).strip()


#: The questions a clean tree has to answer. ``git status`` can report a tree as
#: clean while a tracked file has changed, because it trusts the stat cache it
#: recorded earlier: a file rewritten inside the same second, or restored with its
#: old timestamp, is skipped without its contents being read. These commands
#: refresh the index first and then compare contents, and each of them exits
#: non-zero when there is something to see.
CLEAN_TREE_CHECKS: tuple[tuple[str, ...], ...] = (
    ("git", "update-index", "--refresh"),
    ("git", "diff", "--quiet"),
    ("git", "diff", "--cached", "--quiet"),
    ("git", "ls-files", "--others", "--exclude-standard", "--error-unmatch", "--"),
)


def check_tree_clean(run: Runner) -> None:
    """Refuse a tag over work that is not committed.

    The stat cache is the reason this does not read ``git status``: a status that
    says "clean" is a claim about metadata, and a tag made on a tree that is not
    actually clean is a release nobody can reproduce.
    """
    for command in CLEAN_TREE_CHECKS:
        status, output = run(command)
        if status != 0:
            if command[:2] == ("git", "update-index") and status != 1:
                raise ReleaseError(f"git refused to refresh the index: {output}")
            if command[:2] == ("git", "update-index"):
                continue
            raise ReleaseError(
                "the tree has uncommitted changes, so the tag would not be the tree "
                f"anybody else can check out ({' '.join(command)}):\n{output}"
            )


def check_version(root: Path, wanted: str) -> None:
    """The package must already say the version being released."""
    text = (root / VERSION_FILE).read_text(encoding="utf-8")
    found = VERSION_PATTERN.search(text)
    if found is None:
        raise ReleaseError(f"{VERSION_FILE} has no __version__ line")
    if found.group(1) != wanted:
        raise ReleaseError(
            f"the package says {found.group(1)} but the release is {wanted}: "
            "bump the version in the commit that carries the change"
        )


def check_changelog(root: Path, wanted: str) -> None:
    """The newest release heading must be the version being released."""
    text = (root / CHANGELOG).read_text(encoding="utf-8")
    found = HEADING_PATTERN.search(text)
    if found is None:
        raise ReleaseError(f"{CHANGELOG} has no released version heading")
    if found.group(1) != wanted:
        raise ReleaseError(
            f"the newest changelog entry is {found.group(1)} but the release is {wanted}"
        )


def check_tag_absent(run: Runner, wanted: str) -> None:
    """A tag that exists is never moved, deleted or made again."""
    tag = f"v{wanted}"
    status, output = run(("git", "tag", "--list", tag))
    if status != 0:
        raise ReleaseError(f"git refused to list tags: {output}")
    if output.strip():
        raise ReleaseError(
            f"{tag} already exists; a published tag is never moved or re-created, "
            "so release the next version instead"
        )


def test_files(root: Path) -> list[str]:
    """The test files, sorted, so a shard is the same slice on every machine."""
    return sorted(str(path.relative_to(root)) for path in (root / "tests").glob("test_*.py"))


def shard_files(root: Path, shard: int, of: int) -> list[str]:
    """The test files in one shard, balanced by size rather than by name.

    Round-robin over an alphabetical list puts the two largest files in the same
    shard as often as not, which is how a shard ends up slower than the whole
    suite. The files are placed largest first into whichever shard is lightest, and
    ties break on the name, so the split is the same on every machine.
    """
    sized = sorted(
        (
            (sum(1 for _ in (root / name).read_text(encoding="utf-8").splitlines()), name)
            for name in test_files(root)
        ),
        key=lambda item: (-item[0], item[1]),
    )
    bins: list[list[str]] = [[] for _ in range(of)]
    totals = [0] * of
    for size, name in sized:
        lightest = min(range(of), key=lambda index: (totals[index], index))
        bins[lightest].append(name)
        totals[lightest] += size
    return sorted(bins[shard - 1])


def shard_command(root: Path, shard: int, of: int) -> tuple[str, ...]:
    """The pytest command for one slice of the suite."""
    return ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider", *shard_files(root, shard, of))


def coverage_shard_command(root: Path, shard: int, of: int) -> tuple[str, ...]:
    """The pytest command for one coverage slice, appending to the same data file."""
    files = shard_files(root, shard, of)
    return (
        "python",
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        "--cov",
        "--cov-append",
        "--cov-report=",
        *files,
    )


COVERAGE_REPORT: tuple[str, ...] = ("python", "-m", "coverage", "report", "--fail-under=82")


def run_gates(run: Runner) -> list[str]:
    """Every gate, refusing at the first red one with what it said."""
    passed: list[str] = []
    for name, command in GATES:
        status, output = run(command)
        if status != 0:
            raise ReleaseError(f"the {name} gate is red:\n{output}")
        passed.append(name)
    return passed


def head_of(run: Runner) -> str:
    """The commit the gates ran against, or a refusal if git will not say."""
    status, output = run(("git", "rev-parse", "HEAD"))
    if status != 0:
        raise ReleaseError(f"git refused to name the commit: {output}")
    return output.strip()


def digest_of(payload: dict[str, object]) -> str:
    """A fingerprint of the result, so a file cannot be edited into a pass."""
    body = {key: value for key, value in payload.items() if key != "digest"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def recorded_gates(root: Path, wanted: str, run: Runner) -> list[str]:
    """The gates already recorded green for this commit, if the result still fits."""
    path = root / CHECK_FILE
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(payload, dict) or payload.get("digest") != digest_of(payload):
        return []
    if payload.get("version") != wanted or payload.get("head") != head_of(run):
        return []
    gates = payload.get("gates")
    return [str(name) for name in gates] if isinstance(gates, list) else []


def write_check(root: Path, wanted: str, run: Runner, passed: Sequence[str], now: datetime) -> Path:
    """Record that these gates passed on this commit, and when.

    A gate that already passed on this commit stays recorded: the five gates take
    longer than one command window, so they are run in more than one call and the
    result accumulates. A result from another commit starts again from nothing,
    which is the point of recording the commit at all.
    """
    payload: dict[str, object] = {
        "version": wanted,
        "head": head_of(run),
        "gates": list(passed),
        "checked_at": now.isoformat(),
    }
    payload["digest"] = digest_of(payload)
    path = root / CHECK_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def read_check(root: Path, wanted: str, run: Runner, now: datetime) -> dict[str, object]:
    """The result of the check run this tag is allowed to be written on."""
    path = root / CHECK_FILE
    if not path.is_file():
        raise ReleaseError(
            "there is no check result, so nothing has been proved about this tree; "
            "run release.py --check VERSION first"
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as broken:
        raise ReleaseError(f"the check result cannot be read: {broken}") from broken
    if not isinstance(payload, dict):
        raise ReleaseError("the check result is not a result this script wrote")
    if payload.get("digest") != digest_of(payload):
        raise ReleaseError("the check result was edited after it was written")
    if payload.get("version") != wanted:
        raise ReleaseError(f"the check result is for {payload.get('version')}, not {wanted}")
    checked_at = payload.get("checked_at")
    if not isinstance(checked_at, str):
        raise ReleaseError("the check result has no time on it")
    when = datetime.fromisoformat(checked_at)
    if now - when > CHECK_LIFETIME:
        raise ReleaseError(
            f"the check result is older than {CHECK_LIFETIME.seconds // 60} minutes, "
            "so it is no longer a claim about this tree"
        )
    head = payload.get("head")
    current = head_of(run)
    if head != current:
        raise ReleaseError(
            f"HEAD moved since the gates ran: they ran on {head}, the tree is at {current}"
        )
    gates = payload.get("gates")
    if not isinstance(gates, list) or not gates_complete([str(name) for name in gates]):
        raise ReleaseError("the check result does not cover every gate")
    return payload


def shards_complete(recorded: Sequence[str], gate: str) -> bool:
    """Whether the shards recorded for one gate cover it without a gap."""
    shards = [name.split(":", 1)[1] for name in recorded if name.startswith(f"{gate}:")]
    if not shards:
        return False
    parts = {tuple(int(number) for number in shard.split("/")) for shard in shards}
    denominators = {of for _, of in parts}
    if len(denominators) != 1:
        return False
    of = denominators.pop()
    return {index for index, _ in parts} == set(range(1, of + 1))


def gates_complete(recorded: Sequence[str]) -> bool:
    """Whether a recorded set covers every gate, allowing a suite run in shards.

    A gate recorded in shards counts only when every shard is there. Coverage is
    the exception that proves it: the shards collect the data and the report gate
    is what turns it into a verdict, so ``coverage`` itself has to be recorded.
    """
    known = {name for name, _ in GATES}
    plain = {name for name in recorded if ":" not in name}
    if "tests" not in plain and not shards_complete(recorded, "tests"):
        return False
    if "coverage" not in plain:
        return False
    return known - {"tests", "coverage"} <= plain


def check_only(
    root: Path,
    wanted: str,
    run: Runner,
    now: datetime,
    *,
    only: Sequence[str] | None = None,
    shard: tuple[int, int] | None = None,
) -> list[str]:
    """Run the gates asked for, record what passed, and write no tag.

    With no selection it runs the gates this commit has not recorded yet, which is
    how the five get through in more than one call without any of them being
    skipped.
    """
    check_tree_clean(run)
    check_version(root, wanted)
    check_changelog(root, wanted)
    check_tag_absent(run, wanted)
    known = {name for name, _ in GATES}
    unknown = sorted(set(only or ()) - known)
    if unknown:
        raise ReleaseError(f"there is no gate called {', '.join(unknown)}")
    already = recorded_gates(root, wanted, run)
    wanted_gates = [name for name in only or [n for n, _ in GATES] if name not in already]
    passed = list(already)
    for name in wanted_gates:
        if name == "coverage" and shard is None and shards_complete(passed, "coverage"):
            # The shards have collected the data; this is the verdict on it.
            command = COVERAGE_REPORT
            recorded = "coverage"
        elif name == "coverage" and shard is not None:
            command = coverage_shard_command(root, shard[0], shard[1])
            recorded = f"coverage:{shard[0]}/{shard[1]}"
        elif name == "tests" and shard is not None:
            command = shard_command(root, shard[0], shard[1])
            recorded = f"tests:{shard[0]}/{shard[1]}"
        else:
            command = dict(GATES)[name]
            recorded = name
        status, output = run(command)
        if status != 0:
            raise ReleaseError(f"the {name} gate is red:\n{output}")
        passed.append(recorded)
    write_check(root, wanted, run, passed, now)
    return passed


def tag_only(root: Path, wanted: str, run: Runner, now: datetime) -> list[str]:
    """Write the tag, but only on the commit and the result the gates made."""
    payload = read_check(root, wanted, run, now)
    check_tree_clean(run)
    check_tag_absent(run, wanted)
    status, output = run(("git", "tag", "-a", f"v{wanted}", "-m", f"v{wanted}"))
    if status != 0:
        raise ReleaseError(f"git refused to write the tag: {output}")
    try:
        write_bundle(root, wanted, run)
    except ReleaseError as unwritten:
        # The tag is already on the commit and is what matters; the bundle is a
        # measurement convenience that can be written again with --bundle.
        sys.stderr.write(f"warning: {unwritten.reason}\nwrite it later with --bundle {wanted}\n")
    gates = payload.get("gates")
    return [str(name) for name in gates] if isinstance(gates, list) else []


def bundle_path(root: Path, wanted: str) -> Path:
    """Where the whole history of this release is written, tag and all."""
    return Path(tempfile.gettempdir()) / f"{root.name}-v{wanted}.bundle"


def write_bundle(root: Path, wanted: str, run: Runner) -> Path:
    """Write the repository's whole history beside the tag.

    The history is what a licensing measure prices, and a checkout only holds the
    working tree: a bundle carries every ref, so the measurement is of the same
    repository the tag was written on rather than a copy of it.
    """
    target = bundle_path(root, wanted)
    status, output = run(("git", "bundle", "create", str(target), "--all"))
    if status != 0:
        raise ReleaseError(f"git refused to write the bundle: {output}")
    return target


def release(root: Path, wanted: str, run: Runner, *, dry_run: bool = False) -> list[str]:
    """Check everything, then tag — or stop before the tag when asked to."""
    check_tree_clean(run)
    check_version(root, wanted)
    check_changelog(root, wanted)
    check_tag_absent(run, wanted)
    passed = run_gates(run)
    if not dry_run:
        status, output = run(("git", "tag", "-a", f"v{wanted}", "-m", f"v{wanted}"))
        if status != 0:
            raise ReleaseError(f"git refused to write the tag: {output}")
        try:
            write_bundle(root, wanted, run)
        except ReleaseError as unwritten:
            sys.stderr.write(f"warning: {unwritten.reason}\n")
    return passed


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="release", description="Check every gate and tag the release."
    )
    parser.add_argument("version", metavar="X.Y.Z", help="the version being released")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument(
        "--check",
        action="store_true",
        help="run every gate and record the result, writing no tag",
    )
    stage.add_argument(
        "--bundle",
        action="store_true",
        help="write the history bundle for a tag that was made without one",
    )
    stage.add_argument(
        "--tag",
        action="store_true",
        help="write the tag from a check result that still stands",
    )
    parser.add_argument(
        "--shard",
        metavar="I/N",
        help="with --check --gates tests or coverage: run one slice and record it",
    )
    parser.add_argument(
        "--gates",
        metavar="NAMES",
        help="with --check: only these gates, comma separated (the rest stay unrecorded)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="run every check and stop before writing the tag",
    )
    arguments = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    try:
        if arguments.check:
            only = (
                [name.strip() for name in arguments.gates.split(",") if name.strip()]
                if arguments.gates
                else None
            )
            shard = None
            if arguments.shard:
                index, of = arguments.shard.split("/")
                shard = (int(index), int(of))
            passed = check_only(ROOT, arguments.version, shell, now, only=only, shard=shard)
            written = "checked"
        elif arguments.bundle:
            target = write_bundle(ROOT, arguments.version, shell)
            sys.stdout.write(f"bundled v{arguments.version} to {target}\n")
            return 0
        elif arguments.tag:
            passed = tag_only(ROOT, arguments.version, shell, now)
            written = "tagged"
        else:
            passed = release(ROOT, arguments.version, shell, dry_run=arguments.dry_run)
            written = "checked" if arguments.dry_run else "tagged"
    except ReleaseError as refused:
        sys.stderr.write(f"release refused: {refused.reason}\n")
        return 1
    sys.stdout.write(f"{written} v{arguments.version}: {', '.join(passed)} all green\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
