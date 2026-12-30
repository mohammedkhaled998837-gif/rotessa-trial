"""One spelling for a task, so the reports do not split it.

A task is free text because the list is not closed, but it is grouped by, so two spellings of the
same work were two rows and every report that says what a task costs halved its own answer.
"""

from __future__ import annotations

import pytest

from rotessa.domain.tasks import normalise_task
from tests.cli_harness import json_ok, run, seed


def test_a_task_is_lower_case_with_one_underscore_between_words():
    assert normalise_task("personal care") == "personal_care"
    assert normalise_task("Personal   Care") == "personal_care"
    assert normalise_task("personal_care") == "personal_care"
    assert normalise_task("  medication prompt ") == "medication_prompt"


def test_two_spellings_of_one_task_become_one_row(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(
            capsys,
            "plan",
            "line",
            "CLI-0001",
            "--weekday",
            "wed",
            "--from",
            "12:00",
            "--to",
            "14:00",
            "--minutes",
            "60",
            "--task",
            "personal care",
        )[0]
        == 0
    )
    assert (
        run(
            capsys,
            "plan",
            "line",
            "CLI-0001",
            "--weekday",
            "thu",
            "--from",
            "12:00",
            "--to",
            "14:00",
            "--minutes",
            "60",
            "--task",
            "personal_care",
        )[0]
        == 0
    )
    assert (
        run(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-15")[0]
        == 0
    )
    body = json_ok(capsys, "report", "plan-mix")
    rows = body["rows"] if isinstance(body, dict) and "rows" in body else body
    assert [row["task"] for row in rows] == ["personal_care"]


def test_the_report_still_names_the_task_in_the_documentation(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(
            capsys,
            "plan",
            "line",
            "CLI-0001",
            "--weekday",
            "wed",
            "--from",
            "12:00",
            "--to",
            "14:00",
            "--minutes",
            "60",
            "--task",
            "personal care",
        )[0]
        == 0
    )
    status, out, _ = run(capsys, "plan", "show", "CLI-0001")
    assert status == 0
    assert "personal_care" in out
