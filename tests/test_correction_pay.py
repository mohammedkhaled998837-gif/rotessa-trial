"""An office can fix paid work without rewriting the pay run."""

from __future__ import annotations

from pathlib import Path

import pytest

from rotessa.cli.render.base import signed_hours
from rotessa.store.database import Database
from tests.cli_harness import run
from tests.test_closed_period import DEC, FEB, Desk

DECEMBER = ("--from", DEC[0], "--to", DEC[1])
FEBRUARY = ("--from", FEB[0], "--to", FEB[1])


@pytest.fixture
def office(desk: str, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> Desk:
    return Desk(capsys, monkeypatch)


def work(office: Desk, day: str, minutes: int) -> str:
    office.on(day)
    visit = office.visit(day)
    office.read("visit", "start", visit)
    office.read("visit", "complete", visit, "--minutes", str(minutes), "--note", "signed")
    return visit


def correct(office: Desk, visit: str, minutes: int) -> None:
    office.read("visit", "correct", visit, "--minutes", str(minutes), "--reason", "signed sheet")


def paid_lines(path: str) -> list[tuple[object, ...]]:
    with Database.open(Path(path)) as db:
        return [
            tuple(r)
            for r in db.query_all("SELECT * FROM pay_lines WHERE paid_on IS NOT NULL ORDER BY id")
        ]


def test_paid_correction_is_signed_dated_and_paid_once(office: Desk, desk: str) -> None:
    office.read("carer", "rate", "CAR-0001", "--from", DEC[0], "--rate", "13.50")
    office.read("carer", "rate", "CAR-0001", "--from", "2027-01-01", "--rate", "16.50")
    visit = work(office, "2026-12-28", 50)
    office.on("2027-01-02")
    number = office.read("invoice", "build", "--funder", "FUN-001", *DECEMBER)["number"]
    office.read("invoice", "issue", number)
    assert office.read("pay", "run", *DECEMBER)[0]["amount_cents"] == 1125
    args = ("visit", "correct", visit, "--minutes", "60", "--reason", "signed sheet")
    status, _, message = run(office.capture, *args)
    assert status == 2 and number in message and "pay run 2026-12-01..2026-12-31" in message
    office.on("2027-01-05")
    office.read("pay", "paid", *DECEMBER, "--reference", "BACS1")
    original = paid_lines(desk)
    costs = office.report("carer-cost", DEC)
    assert (costs[0]["cost_cents"], costs[0]["delivered_minutes"]) == (1125, 50)
    closed = {
        n: office.report(n, DEC)
        for n in (
            "notes",
            "pay-run-trend",
            "billing-hours",
            "margin",
            "utilisation",
            "compliance",
            "carer-cost-trend",
        )
    }
    work(office, "2027-02-01", 60)
    office.on("2027-02-10")
    status, _, message = run(office.capture, *args)
    assert status == 2 and number in message and "paid on 2027-01-05" in message
    office.read("invoice", "void", number, "--reason", "signed sheet")
    correct(office, visit, 60)
    assert office.read("pay", "run", "--from", "2027-02-02", "--to", "2027-02-09") == []
    office.on("2027-02-11")
    correct(office, visit, 55)
    correct(office, visit, 55)
    replacement = office.read("invoice", "build", "--funder", "FUN-001", *DECEMBER)
    assert replacement["minutes_billed"] == 55
    office.read("invoice", "issue", replacement["number"])
    office.on("2027-03-01")
    lines = office.read("pay", "run", *FEBRUARY)
    assert len(lines) == 3
    assert (lines[0]["minutes"], lines[0]["amount_cents"]) == (60, 1650)
    assert [
        (r["corrected_on"], r["visit_id"], r["rate_cents"], r["minutes"], r["amount_cents"])
        for r in lines[1:]
    ] == [
        ("2027-02-10", visit, 1350, 10, 225),
        ("2027-02-11", visit, 1350, -5, -113),
    ]
    for window in (DEC, FEB):
        for name in (
            "pay-line-rate-mismatch",
            "pay-line-no-visits",
            "pay-variance",
            "pay-under-rate",
        ):
            assert office.report(name, window) == []
    assert office.read("report", "pay-line-period-overlap") == []
    assert office.read("pay", "variance", *DECEMBER) == []
    assert office.read("pay", "variance", *FEBRUARY) == []
    assert paid_lines(desk) == original
    assert office.report("carer-cost", DEC) == costs
    for name, snapshot in closed.items():
        assert office.report(name, DEC) == snapshot, name
    assert office.report("carer-cost", ("2027-02-10", "2027-02-10"))[0]["cost_cents"] == 225
    office.read("pay", "void", *FEBRUARY, "--reason", "check transfer")
    assert office.read("pay", "run", *FEBRUARY) == lines
    office.read("pay", "paid", *FEBRUARY, "--reference", "BACS2")
    assert office.read("pay", "run", "--from", "2027-03-01", "--to", "2027-03-31") == []


def test_reduction_without_new_visits_or_an_invoice(office: Desk) -> None:
    visit = work(office, "2026-12-28", 60)
    office.on("2027-01-05")
    office.read("pay", "run", *DECEMBER)
    office.read("pay", "paid", *DECEMBER)
    office.on("2027-02-10")
    correct(office, visit, 50)
    status, out, _ = run(office.capture, "pay", "run", *FEBRUARY)
    assert status == 0 and "2027-02-10" in out and visit in out and "-2.50" in out
    assert office.report("carer-cost", DEC)[0]["delivered_minutes"] == 60
    assert office.report("carer-cost", FEB)[0]["delivered_minutes"] == -10


def test_start_needs_the_scheduled_day_even_with_late(office: Desk) -> None:
    visit = office.visit("2026-03-02")
    office.on("2026-12-31")
    office.refuse("visit", "start", visit, message="scheduled day")
    office.refuse("visit", "start", visit, "--late", message="scheduled day")
    office.env.setenv("ROTESSA_NOW", "2026-03-02T14:00:00Z")
    office.refuse("visit", "start", visit, message="--late")
    office.read("visit", "start", visit, "--late")


def test_a_forgotten_visit_is_written_up_the_next_day(office: Desk) -> None:
    visit = office.visit("2026-03-02")
    office.env.setenv("ROTESSA_NOW", "2026-03-02T08:00:00Z")
    office.refuse("visit", "start", visit, "--at", "09:05", message="future")
    office.on("2026-03-03")
    office.refuse("visit", "start", visit, message="scheduled day")
    office.refuse("visit", "start", visit, "--at", "14:00", message="--late")
    office.read("visit", "start", visit, "--at", "09:05")
    office.read("visit", "complete", visit, "--minutes", "60")
    late = office.report("lateness", ("2026-03-02", "2026-03-02"))
    assert late == []
    billed = office.report("billing-hours", ("2026-03-01", "2026-03-31"))
    assert billed[0]["delivered_minutes"] == 60


def test_background_check_name_and_old_storage_code(office: Desk) -> None:
    for spelling in ("background-check", "dbs"):
        code, out, _ = run(office.capture, "report", "credential-missing", "--kind", spelling)
        assert code == 0 and "background check" in out and "dbs" not in out
    office.read(
        "credential",
        "add",
        "CAR-0001",
        "--kind",
        "background-check",
        "--issued",
        "2026-01-01",
        "--expires",
        "2027-01-01",
    )
    assert office.read("credential", "list", "CAR-0001")[0]["kind"] == "dbs"
    assert office.read("report", "credential-missing", "--kind", "dbs") == []


def test_signed_hours_are_unambiguous() -> None:
    assert signed_hours(1875) == "31:15"
    assert signed_hours(-5) == "-0:05"
