"""One month of care, through the real commands, read back from every report.

The tests elsewhere check one feature at a time. A coordinator's month does not
work that way: a visit is delivered, invoiced, queried by the funder, part paid by
a single transfer, and the argument settled weeks later. This walks that month
through the command line and reads the same money out of every surface that
claims to know it, so a feature that is right alone but wrong beside another one
fails here.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from rotessa.cli.main import main
from tests.desk_day import after_care


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setenv("ROTESSA_DB", str(tmp_path / "desk.db"))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    yield str(tmp_path / "desk.db")


def run(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str]:
    status = main(list(args))
    captured = capsys.readouterr()
    return status, captured.out


def ok(capsys: pytest.CaptureFixture[str], *args: str) -> Any:
    status, out = run(capsys, *args, "--json")
    assert status == 0, out
    return json.loads(out)


def report(capsys: pytest.CaptureFixture[str], *args: str) -> Any:
    """A report may answer "yes, there is something to see" with exit 1."""
    status, out = run(capsys, *args, "--json")
    assert status in (0, 1), out
    return json.loads(out)


def text(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    status, out = run(capsys, *args)
    assert status == 0, out
    return out


def seed(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(capsys, "db", "init")[0] == 0
    ok(
        capsys,
        "funder",
        "add",
        "--name",
        "City Council",
        "--rate",
        "24.00",
        "--funded-minutes",
        "120",
    )
    ok(capsys, "client", "add", "--name", "Ada Mensah", "--funder", "FUN-001")
    ok(capsys, "plan", "add", "CLI-0001", "--starts", "2026-03-02")
    ok(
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
    )
    ok(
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
    )
    ok(
        capsys,
        "training",
        "add",
        "CAR-0001",
        "--course",
        "moving_and_handling",
        "--completed",
        "2026-02-02",
    )
    ok(capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-09")
    ok(capsys, "rota", "cover", "--from", "2026-03-02", "--to", "2026-03-09")


def delivered_invoice(capsys: pytest.CaptureFixture[str]) -> str:
    """One visit delivered, one invoice for it, issued and due."""
    day = ok(capsys, "visit", "day", "--on", "2026-03-02")
    visit_id = day[0]["id"]
    assert run(capsys, "visit", "start", visit_id)[0] == 0
    assert run(capsys, "visit", "complete", visit_id, "--minutes", "60")[0] == 0
    invoice = ok(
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
    number = invoice["number"]
    after_care()
    ok(capsys, "invoice", "issue", number, "--on", "2026-03-16")
    return str(number)


def test_a_month_of_queried_and_part_paid_money_agrees_everywhere(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    number = delivered_invoice(capsys)

    disputed = ok(
        capsys,
        "invoice",
        "dispute",
        number,
        "--amount",
        "9.00",
        "--reason",
        "queried",
        "--on",
        "2026-03-20",
    )
    assert disputed["total_cents"] == 2_400
    assert disputed["disputed_cents"] == 900

    paid = ok(
        capsys,
        "invoice",
        "allocate",
        "--funder",
        "FUN-001",
        "--amount",
        "15.00",
        "--on",
        "2026-03-25",
    )
    assert [row["amount_cents"] for row in paid] == [1_500]

    ageing = report(capsys, "report", "ageing", "--as-of", "2026-04-20")
    assert ageing["overdue_cents"] == 0

    invoice = ok(capsys, "invoice", "show", number)
    assert invoice["state"] == "part_paid"
    assert invoice["credited_cents"] == 0
    assert invoice["disputed_cents"] == 900

    statement = ok(
        capsys,
        "funder",
        "statement",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-04-30",
    )
    assert statement["invoiced_cents"] == 2_400
    assert statement["paid_cents"] == 1_500
    assert statement["in_query_cents"] == 900
    assert statement["closing_cents"] == 900

    open_disputes = report(capsys, "report", "disputes", "--as-of", "2026-04-20")
    assert [(row["invoice"], row["amount_cents"]) for row in open_disputes] == [(number, 900)]


def test_settling_the_argument_moves_the_money_and_every_report_follows(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    number = delivered_invoice(capsys)
    disputed = ok(
        capsys,
        "invoice",
        "dispute",
        number,
        "--amount",
        "9.00",
        "--reason",
        "queried",
        "--on",
        "2026-03-20",
    )
    ok(
        capsys,
        "invoice",
        "allocate",
        "--funder",
        "FUN-001",
        "--amount",
        "15.00",
        "--on",
        "2026-03-25",
    )

    settled = ok(
        capsys,
        "invoice",
        "settle",
        disputed["dispute"]["id"],
        "--outcome",
        "accepted",
        "--on",
        "2026-04-02",
    )

    assert settled["credited_cents"] == 900
    assert settled["disputed_cents"] == 0
    assert settled["state"] == "paid"

    statement = ok(
        capsys,
        "funder",
        "statement",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-04-30",
    )
    assert statement["credited_cents"] == 900
    assert statement["in_query_cents"] == 0
    assert statement["closing_cents"] == 0

    assert report(capsys, "report", "disputes", "--as-of", "2026-04-20") == []
    assert report(capsys, "report", "ageing", "--as-of", "2026-04-20")["overdue_cents"] == 0
    assert ok(capsys, "invoice", "credits", number)[0]["amount_cents"] == 900


def test_a_rejected_argument_puts_the_claim_back_and_chasing_resumes(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    number = delivered_invoice(capsys)
    disputed = ok(
        capsys,
        "invoice",
        "dispute",
        number,
        "--amount",
        "9.00",
        "--reason",
        "queried",
        "--on",
        "2026-03-20",
    )

    ok(
        capsys,
        "invoice",
        "settle",
        disputed["dispute"]["id"],
        "--outcome",
        "rejected",
        "--on",
        "2026-04-19",
    )
    assert report(capsys, "report", "ageing", "--as-of", "2026-04-18")["overdue_cents"] == 1_500

    assert ok(capsys, "invoice", "show", number)["disputed_cents"] == 0
    ageing = report(capsys, "report", "ageing", "--as-of", "2026-04-20")
    assert ageing["overdue_cents"] == 2_400
    assert report(capsys, "report", "disputes", "--as-of", "2026-04-20") == []
    reminder = text(capsys, "invoice", "remind", number, "--channel", "email", "--on", "2026-04-21")
    assert "reminder" in reminder.lower()
