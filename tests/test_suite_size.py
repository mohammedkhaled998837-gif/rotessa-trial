"""The suite may grow and may not shrink.

A test file that is replaced rather than extended takes its guards with it, and
nothing fails: the gates stay green because the missing tests are not there to
fail. These tests hold the counts recorded in ``tests/baseline_tests.json`` so a
lost file or a dropped test is a red gate, and a deliberate shrink has to be
written down rather than slipped in.
"""

from __future__ import annotations

from pathlib import Path

from scripts.test_baseline import BASELINE, count_tests, load, survey


def test_no_test_file_has_disappeared() -> None:
    recorded = load()
    present = survey()

    missing = sorted(set(recorded) - set(present))

    assert not missing, f"test files that were removed: {', '.join(missing)}"


def test_no_test_file_holds_fewer_tests_than_it_did() -> None:
    recorded = load()
    present = survey()

    shrank = {
        name: (recorded[name], present[name])
        for name in present
        if name in recorded and present[name] < recorded[name]
    }

    assert not shrank, f"test files that lost tests: {shrank}"


def test_the_whole_suite_is_no_smaller_than_it_was() -> None:
    recorded = load()
    present = survey()

    assert sum(present.values()) >= sum(recorded.values())


def test_the_baseline_covers_every_test_file() -> None:
    recorded = load()
    present = survey()

    assert set(present) <= set(recorded), "a test file is missing from the baseline"


def test_every_recorded_count_matches_its_file() -> None:
    for name, count in load().items():
        assert count_tests(Path("tests") / name) == count, f"{name} changed size"


def test_the_baseline_file_itself_is_tracked() -> None:
    assert BASELINE.exists()
    assert BASELINE.read_text(encoding="utf-8").strip()
