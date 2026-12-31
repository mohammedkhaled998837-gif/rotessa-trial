"""The harness the command-line tests share: a desk, a runner, and a seeded month.

Every test that walks a real command needs the same three things - a database in a
temporary directory, a way to run one command and read its streams, and a desk with
a funder, a client and a carer on it. They live here so a test file split by route
does not copy them.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from rotessa.cli.main import main
from tests.desk_day import after_care


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    """Run one command and return its status, stdout and stderr."""
    status = main(list(args))
    captured = capsys.readouterr()
    return status, captured.out, captured.err


def json_run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, Any]:
    status, out, _ = run(capsys, *args, "--json")
    return status, json.loads(out)


def json_ok(capsys: pytest.CaptureFixture[str], *args: str) -> Any:
    """Run one command as JSON, insisting that it succeeded."""
    status, body = json_run(capsys, *args)
    assert status == 0
    return body


def week_of_care(capsys: pytest.CaptureFixture[str]) -> None:
    """Generate and cover one week of visits, without touching a visit."""
    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-08")
    json_ok(capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-08")


def generated_visit(capsys: pytest.CaptureFixture[str], *, on: str = "2026-03-02") -> str:
    """Generate the visits for one day and return the first one's id."""
    json_ok(capsys, "rota", "generate", "CLI-0001", "--from", on, "--to", on)
    _, day = json_run(capsys, "visit", "day", "--on", on)
    return str(day[0]["id"])


def a_completed_visit(capsys: pytest.CaptureFixture[str]) -> str:
    """One week of care with its first visit started and completed."""
    week_of_care(capsys)
    _, day = json_run(capsys, "visit", "day", "--on", "2026-03-02")
    visit_id = str(day[0]["id"])
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    assert run(capsys, "visit", "complete", visit_id, "--minutes", "60")[0] == 0
    after_care()
    return visit_id


def an_issued_invoice(capsys: pytest.CaptureFixture[str]) -> str:
    """The March invoice for the seeded funder, built and issued."""
    invoice = json_ok(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )
    assert run(capsys, "invoice", "issue", invoice["number"], "--on", "2026-03-09")[0] == 0
    return str(invoice["number"])


def seed(capsys: pytest.CaptureFixture[str]) -> None:
    """A funder, a client with a plan, and a carer, all through the CLI."""
    assert run(capsys, "db", "init")[0] == 0
    assert (
        run(
            capsys,
            "funder",
            "add",
            "--name",
            "City Council",
            "--rate",
            "24.00",
            "--funded-minutes",
            "120",
        )[0]
        == 0
    )
    assert run(capsys, "client", "add", "--name", "Ada Mensah", "--funder", "FUN-001")[0] == 0
    assert run(capsys, "plan", "add", "CLI-0001", "--starts", "2026-03-02")[0] == 0
    assert (
        run(
            capsys,
            "plan",
            "line",
            "CLI-0001",
            "--weekday",
            "mon",
            "--from",
            "09:00",
            "--to",
            "11:00",
            "--minutes",
            "60",
            "--task",
            "personal care",
            "--skill",
            "moving",
        )[0]
        == 0
    )
    assert (
        run(
            capsys,
            "carer",
            "add",
            "--name",
            "Nadia Haddad",
            "--contract",
            "600",
            "--pay",
            "15.00",
            "--skill",
            "moving",
        )[0]
        == 0
    )
    assert (
        run(
            capsys,
            "training",
            "add",
            "CAR-0001",
            "--course",
            "moving_and_handling",
            "--completed",
            "2026-02-02",
        )[0]
        == 0
    )
