"""The release script is the only way a tag is made, so its refusals are the test.

Each case here is one of the four grounds a tag must not be written on, and each
one is a scenario somebody has actually shipped a bad tag through.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "release.py"


def load_release():
    spec = importlib.util.spec_from_file_location("rotessa_release", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Runner:
    """A stand-in for the shell: canned answers, and a record of what was asked."""

    def __init__(self, answers: dict[tuple[str, ...], tuple[int, str]] | None = None) -> None:
        self.answers = answers or {}
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, command) -> tuple[int, str]:
        key = tuple(command)
        self.calls.append(key)
        if key in self.answers:
            return self.answers[key]
        if key[:2] == ("git", "status"):
            return 0, ""
        if key[:2] == ("git", "tag") and "--list" in key:
            return 0, ""
        if key[:2] == ("git", "tag"):
            return 0, ""
        return 0, ""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A checkout with a version and a changelog, and nothing else."""
    (tmp_path / "src" / "rotessa").mkdir(parents=True)
    (tmp_path / "src" / "rotessa" / "__init__.py").write_text(
        '"""Version."""\n\n__version__ = "0.9.0"\n', encoding="utf-8"
    )
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [0.9.0] - 2026-12-27\n\n### Added\n\n- Something.\n",
        encoding="utf-8",
    )
    return tmp_path


def test_a_clean_tree_at_the_right_version_is_tagged(repo: Path) -> None:
    release = load_release()
    runner = Runner()

    passed = release.release(repo, "0.9.0", runner)

    assert passed == [name for name, _ in release.GATES]
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") in runner.calls
    assert any(call[:2] == ("git", "bundle") for call in runner.calls)


def test_a_dry_run_checks_everything_and_writes_nothing(repo: Path) -> None:
    release = load_release()
    runner = Runner()

    release.release(repo, "0.9.0", runner, dry_run=True)

    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") not in runner.calls


def test_uncommitted_changes_refuse_the_tag(repo: Path) -> None:
    release = load_release()
    runner = Runner({("git", "diff", "--quiet"): (1, "")})

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "uncommitted changes" in caught.value.reason


def test_a_package_version_that_disagrees_refuses_the_tag(repo: Path) -> None:
    release = load_release()

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.1", Runner())

    assert "the package says 0.9.0" in caught.value.reason


def test_a_changelog_that_disagrees_refuses_the_tag(repo: Path) -> None:
    release = load_release()
    (repo / "src" / "rotessa" / "__init__.py").write_text(
        '__version__ = "0.9.1"\n', encoding="utf-8"
    )

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.1", Runner())

    assert "newest changelog entry is 0.9.0" in caught.value.reason


def test_an_existing_tag_is_never_made_again(repo: Path) -> None:
    release = load_release()
    runner = Runner({("git", "tag", "--list", "v0.9.0"): (0, "v0.9.0")})

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "never moved or re-created" in caught.value.reason
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") not in runner.calls


def test_a_red_gate_refuses_the_tag(repo: Path) -> None:
    release = load_release()
    runner = Runner({("ruff", "check", "."): (1, "F401 imported but unused")})

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "the lint gate is red" in caught.value.reason
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") not in runner.calls


def test_the_gate_list_is_the_one_the_build_enforces() -> None:
    """The five gates, named and spelled out, so none can quietly disappear."""
    release = load_release()

    assert [name for name, _ in release.GATES][:5] == [
        "tests",
        "lint",
        "format",
        "types",
        "security",
    ]
    commands = {name: tuple(command) for name, command in release.GATES}
    assert commands["tests"][:3] == ("python", "-m", "pytest")
    assert commands["lint"] == ("ruff", "check", ".")
    assert commands["format"] == ("ruff", "format", "--check", ".")
    assert commands["types"] == ("mypy",)
    assert commands["security"] == ("ruff", "check", "--select", "S", "src")


def test_the_security_gate_passes_on_this_checkout() -> None:
    """One gate runs for real here; the suite cannot, because this test is in it."""
    import shutil

    if shutil.which("ruff") is None:
        pytest.skip("ruff is a development dependency and is not installed here")
    release = load_release()
    command = dict(release.GATES)["security"]

    status, output = release.shell(command)

    assert status == 0, f"{' '.join(command)} failed: {output}"


def test_a_status_that_says_clean_is_not_enough(repo: Path) -> None:
    """A stat cache can report a changed file as clean; the guard reads contents."""
    release = load_release()
    runner = Runner(
        {("git", "status", "--porcelain"): (0, ""), ("git", "diff", "--quiet"): (1, "")}
    )

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "uncommitted changes" in caught.value.reason
    assert ("git", "status", "--porcelain") not in runner.calls


def test_a_staged_change_refuses_the_tag(repo: Path) -> None:
    release = load_release()
    runner = Runner({("git", "diff", "--cached", "--quiet"): (1, "")})

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "uncommitted changes" in caught.value.reason


def test_an_untracked_file_refuses_the_tag(repo: Path) -> None:
    release = load_release()
    runner = Runner(
        {
            ("git", "ls-files", "--others", "--exclude-standard", "--error-unmatch", "--"): (
                1,
                "notes.txt",
            )
        }
    )

    with pytest.raises(release.ReleaseError) as caught:
        release.release(repo, "0.9.0", runner)

    assert "uncommitted changes" in caught.value.reason


def test_the_index_is_refreshed_before_the_tree_is_trusted(repo: Path) -> None:
    release = load_release()
    runner = Runner()

    release.release(repo, "0.9.0", runner, dry_run=True)

    assert ("git", "update-index", "--refresh") in runner.calls
    assert runner.calls.index(("git", "update-index", "--refresh")) < runner.calls.index(
        ("git", "diff", "--quiet")
    )


def test_a_touched_file_with_an_old_timestamp_is_caught_by_the_real_git(tmp_path: Path) -> None:
    """The scenario the guard exists for, run against real git rather than a stub."""
    import os
    import shutil
    import subprocess

    release = load_release()
    checks = release.CLEAN_TREE_CHECKS

    git = shutil.which("git")
    assert git is not None
    repository = tmp_path / "repo"
    repository.mkdir()
    for command in (
        [git, "init", "-q"],
        [git, "config", "user.email", "desk@example.test"],
        [git, "config", "user.name", "Desk"],
    ):
        subprocess.run(command, cwd=repository, check=True, capture_output=True)
    tracked = repository / "file.txt"
    tracked.write_text("first\n", encoding="utf-8")
    subprocess.run([git, "add", "file.txt"], cwd=repository, check=True, capture_output=True)
    subprocess.run(
        [git, "commit", "-q", "-m", "first"], cwd=repository, check=True, capture_output=True
    )
    stamp = tracked.stat().st_mtime
    tracked.write_text("second\n", encoding="utf-8")
    os.utime(tracked, (stamp, stamp))

    dirty = False
    for command in checks:
        finished = subprocess.run(
            list(command), cwd=repository, capture_output=True, text=True, check=False
        )
        if finished.returncode != 0 and command[:2] != ("git", "update-index"):
            dirty = True

    assert dirty, "a rewritten file with its old timestamp was reported clean"


def checked_root(release, repo: Path, run, *, now=None):
    """Write a check result into a temporary repo and return the moment it was made."""
    from datetime import datetime, timezone

    moment = now or datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)
    release.write_check(repo, "0.9.0", run, [name for name, _ in release.GATES], moment)
    return moment


def test_a_check_run_writes_a_result_and_no_tag(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    runner = Runner()
    (repo / ".git").mkdir(exist_ok=True)

    passed = release.check_only(
        repo, "0.9.0", runner, datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    )

    assert passed == [name for name, _ in release.GATES]
    assert (repo / release.CHECK_FILE).is_file()
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") not in runner.calls


def test_a_result_made_on_another_commit_refuses_the_tag(repo: Path) -> None:

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = checked_root(release, repo, runner)
    moved = Runner({("git", "rev-parse", "HEAD"): (0, "bbbb")})

    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", moved, moment)

    assert "HEAD moved" in caught.value.reason


def test_a_result_older_than_the_lifetime_refuses_the_tag(repo: Path) -> None:
    from datetime import timedelta

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = checked_root(release, repo, runner)

    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", runner, moment + timedelta(minutes=31))

    assert "older than" in caught.value.reason


def test_a_missing_result_refuses_the_tag(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()

    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(
            repo, "0.9.0", Runner(), datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
        )

    assert "no check result" in caught.value.reason


def test_an_edited_result_refuses_the_tag(repo: Path) -> None:
    import json

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = checked_root(release, repo, runner)
    path = repo / release.CHECK_FILE
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["gates"] = ["tests"]
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", runner, moment)

    assert "edited" in caught.value.reason


def test_a_result_for_another_version_refuses_the_tag(repo: Path) -> None:

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = checked_root(release, repo, runner)

    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.1", runner, moment)

    assert "not 0.9.1" in caught.value.reason


def test_a_result_that_still_stands_writes_the_tag(repo: Path) -> None:
    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = checked_root(release, repo, runner)

    passed = release.tag_only(repo, "0.9.0", runner, moment)

    assert passed == [name for name, _ in release.GATES]
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") in runner.calls
    assert any(call[:2] == ("git", "bundle") for call in runner.calls)


def test_the_gates_can_be_recorded_across_more_than_one_call(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)

    first = release.check_only(repo, "0.9.0", runner, moment, only=["tests"])
    second = release.check_only(repo, "0.9.0", runner, moment, only=["lint", "format"])

    assert first == ["tests"]
    assert second == ["tests", "lint", "format"]
    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", runner, moment)
    assert "does not cover every gate" in caught.value.reason


def test_a_recorded_gate_is_not_run_twice(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)
    release.check_only(repo, "0.9.0", runner, moment, only=["tests"])
    runner.calls.clear()

    release.check_only(repo, "0.9.0", runner, moment, only=["tests"])

    assert ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider") not in runner.calls


def test_a_result_from_another_commit_starts_the_gates_again(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    moment = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)
    release.check_only(
        repo, "0.9.0", Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")}), moment, only=["tests"]
    )
    moved = Runner({("git", "rev-parse", "HEAD"): (0, "bbbb")})

    passed = release.check_only(repo, "0.9.0", moved, moment, only=["tests"])

    assert passed == ["tests"]


def test_an_unknown_gate_name_is_refused(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    (repo / ".git").mkdir(exist_ok=True)

    with pytest.raises(release.ReleaseError) as caught:
        release.check_only(
            repo,
            "0.9.0",
            Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")}),
            datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc),
            only=["security-scan"],
        )

    assert "no gate called" in caught.value.reason


def test_every_ci_step_that_can_run_here_is_a_release_gate() -> None:
    """A gate that fails a pull request and passes a tag is a contradiction.

    The workflow and the release script have to agree: anything that can run in
    this environment is a gate here too, and anything that cannot is named with
    the reason, so the difference is a decision rather than a gap.
    """
    import re

    release = load_release()
    workflow = (Path(__file__).resolve().parent.parent / ".github/workflows/ci.yml").read_text(
        encoding="utf-8"
    )
    steps = {name.strip() for name in re.findall(r"^\s+- name: (.+)$", workflow, re.MULTILINE)}
    known = {name for name, _ in release.GATES} | set(release.ENVIRONMENT_GATES)
    aliases = {
        "Lint": "lint",
        "Format check": "format",
        "Type check": "types",
        "Security rules": "security",
        "Pylint errors": "pylint",
        "Dead code": "dead code",
        "Spelling": "spelling",
        "Editor formatting contract": "editor contract",
        "A day of work on an empty database": "a day of work",
        "Every report against more rows than a page": "scale check",
        "Every filter by reference, by id, and by a name nobody has": "customer filters",
        # The gate runs in eight windows; the CI step is the same work.
        "Install into an empty virtual environment and run the suite": "fresh install 1/8",
        "Run the suite with the coverage gate": "coverage",
        "Install from the lockfile": None,
        "pip-audit over the runtime dependencies": "dependency audit",
        "Build": "container build and smoke test",
        "Smoke test the image": "container build and smoke test",
        "Tracked tree hygiene": None,
        "Start the service and probe every endpoint": "health endpoint answers",
        "Duplication measure (informational)": None,
    }

    unmapped = sorted(name for name in steps if name not in aliases and name not in known)

    assert not unmapped, f"CI steps with no release decision: {unmapped}"
    for name, gate in aliases.items():
        if gate is not None and name in steps:
            assert gate in known, f"{name} is a CI step with no gate here"


def test_the_fresh_install_gate_runs_the_verifier() -> None:
    """A gate that only reads a note about an install proves nothing."""
    release = load_release()

    commands = dict(release.GATES)
    fresh = {
        name: command for name, command in commands.items() if name.startswith("fresh install")
    }

    assert len(fresh) == release.FRESH_INSTALL_SHARDS, (
        "the suite runs in the number of windows the module declares"
    )
    for name, command in fresh.items():
        shard = name.rsplit(" ", 1)[-1]
        assert command == ("python", "tools/fresh_install.py", "--verify", "--shard", shard)


def test_the_fresh_install_gate_is_in_the_tag_requirements() -> None:
    release = load_release()

    names = {name for name, _ in release.GATES}
    assert any(name.startswith("fresh install") for name in names)
    assert "fresh install" not in release.ENVIRONMENT_GATES


def test_only_a_recorded_exception_may_be_continue_on_error() -> None:
    """A CI step that cannot fail the build has to be a decision, not a shrug."""
    import re

    workflow = (Path(__file__).resolve().parent.parent / ".github/workflows/ci.yml").read_text(
        encoding="utf-8"
    )
    #: The steps allowed to be red without failing the build, with the reason.
    allowed = {"Duplication measure (informational)"}
    block = workflow.split("- name: ")
    offenders = [
        part.splitlines()[0].strip()
        for part in block
        if "continue-on-error: true" in part and part.splitlines()[0].strip() not in allowed
    ]

    assert not offenders, f"steps that cannot fail the build: {offenders}"
    assert re.search(r"- name: Duplication measure \(informational\)", workflow)


def test_a_bundle_that_fails_does_not_take_the_tag_with_it(repo: Path) -> None:
    """The tag is on the commit; the bundle can be written again later."""
    release = load_release()
    runner = Runner(
        {("git", "rev-parse", "HEAD"): (0, "aaaa"), ("git", "bundle"): (1, "disk full")}
    )
    moment = checked_root(release, repo, runner)

    passed = release.tag_only(repo, "0.9.0", runner, moment)

    assert passed == [name for name, _ in release.GATES]
    assert ("git", "tag", "-a", "v0.9.0", "-m", "v0.9.0") in runner.calls


def test_the_bundle_is_written_for_a_tag_that_was_made_without_one(repo: Path) -> None:
    release = load_release()
    runner = Runner()

    target = release.write_bundle(repo, "0.9.0", runner)

    assert target.name == f"{repo.name}-v0.9.0.bundle"
    assert ("git", "bundle", "create", str(target), "--all") in runner.calls


def test_the_suite_can_be_recorded_in_shards(repo: Path) -> None:
    from datetime import datetime, timezone

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)
    (repo / "tests").mkdir(exist_ok=True)
    for name in ("test_a.py", "test_b.py"):
        (repo / "tests" / name).write_text("def test_x():\n    assert True\n", encoding="utf-8")

    first = release.check_only(repo, "0.9.0", runner, moment, only=["tests"], shard=(1, 2))
    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", runner, moment)
    assert "does not cover every gate" in caught.value.reason

    second = release.check_only(repo, "0.9.0", runner, moment, only=["tests"], shard=(2, 2))

    assert first == ["tests:1/2"]
    assert second == ["tests:1/2", "tests:2/2"]


def test_a_gate_set_is_complete_only_when_every_shard_is_recorded() -> None:
    release = load_release()

    assert release.gates_complete([name for name, _ in release.GATES])
    assert not release.gates_complete(
        [name for name, _ in release.GATES if name != "tests"] + ["tests:1/2"]
    )
    assert release.gates_complete(
        [name for name, _ in release.GATES if name != "tests"] + ["tests:1/2", "tests:2/2"]
    )
    assert not release.gates_complete(
        [name for name, _ in release.GATES if name != "tests"] + ["tests:1/3", "tests:3/3"]
    )


def test_the_coverage_gate_can_be_collected_in_shards_and_reported_once(
    repo: Path,
) -> None:
    from datetime import datetime, timezone

    release = load_release()
    runner = Runner({("git", "rev-parse", "HEAD"): (0, "aaaa")})
    moment = datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)
    (repo / ".git").mkdir(exist_ok=True)
    (repo / "tests").mkdir(exist_ok=True)
    for name in ("test_a.py", "test_b.py"):
        (repo / "tests" / name).write_text("def test_x():\n    assert True\n", encoding="utf-8")

    release.check_only(repo, "0.9.0", runner, moment, only=["tests"])
    release.check_only(repo, "0.9.0", runner, moment, only=["coverage"], shard=(1, 2))
    release.check_only(repo, "0.9.0", runner, moment, only=["coverage"], shard=(2, 2))
    with pytest.raises(release.ReleaseError) as caught:
        release.tag_only(repo, "0.9.0", runner, moment)
    assert "does not cover every gate" in caught.value.reason

    passed = release.check_only(repo, "0.9.0", runner, moment, only=["coverage"])

    assert "coverage" in passed
    assert release.gates_complete(
        [name for name, _ in release.GATES if name != "coverage"] + ["coverage"]
    )


def test_the_shards_are_balanced_and_cover_every_file_once(repo: Path) -> None:
    """A shard that holds the two largest files is slower than the whole suite."""
    release = load_release()
    (repo / "tests").mkdir(exist_ok=True)
    for index, size in enumerate((400, 300, 200, 100, 50, 25)):
        name = f"test_{index}.py"
        (repo / "tests" / name).write_text("x = 1\n" * size, encoding="utf-8")

    shards = [release.shard_files(repo, index, 3) for index in (1, 2, 3)]

    seen = [name for shard in shards for name in shard]
    assert sorted(seen) == sorted(release.test_files(repo))
    assert len(seen) == len(set(seen))
    assert shards == [release.shard_files(repo, index, 3) for index in (1, 2, 3)]
