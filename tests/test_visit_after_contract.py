"""Visits dated after the contract that funds them ended.

Serving notice gives a contract an end day. The rota is built from care plans, which know nothing
about contracts, so the days after the end are exactly the days nobody is paying for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import notice as notice_rules
from rotessa.domain import terms as term_rules
from rotessa.domain import visit_after_contract as after_rules
from rotessa.specs.enums import VisitState
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree_and_serve(database, *, notice_days: int) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=MONDAY,
        minimum_weekly_minutes=900,
        notice_days=notice_days,
        uplift_bp=0,
        note="",
        actor="trial",
    )
    notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="trial"
    )


def test_the_rota_stops_on_the_day_the_contract_ends(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    serve_seven_days_notice(capsys)
    generated = json_ok(
        capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-22"
    )
    assert generated["after_contract"] > 0
    _, day, _ = run(capsys, "visit", "day", "--on", "2026-03-12")
    assert day.strip() == "No visits."


def test_a_contract_with_no_notice_still_rosters_the_whole_window(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    generated = json_ok(
        capsys, "rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-22"
    )
    assert generated["after_contract"] == 0
    assert generated["created"] > 0


def test_the_report_finds_a_visit_after_the_contract_ended(database, seeded):
    agree_and_serve(database, notice_days=7)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 12), minutes=45, state=VisitState.COMPLETED)
    report = after_rules.visits_after_contract(database, start=MONDAY, end=date(2026, 3, 31))
    assert report.visits == 1
    assert report.rows[0].days_after == 3
    assert report.delivered_minutes == 45
    assert report.undelivered == 0


def test_a_visit_before_the_end_is_not_reported(database, seeded):
    agree_and_serve(database, notice_days=7)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 9), minutes=45, state=VisitState.COMPLETED)
    report = after_rules.visits_after_contract(database, start=MONDAY, end=date(2026, 3, 31))
    assert report.rows == ()


def test_a_planned_visit_after_the_end_counts_as_undelivered(database, seeded):
    agree_and_serve(database, notice_days=7)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 16), state=VisitState.PLANNED)
    report = after_rules.visits_after_contract(database, start=MONDAY, end=date(2026, 3, 31))
    assert report.visits == 1
    assert report.undelivered == 1
    assert report.delivered_minutes == 0


def serve_seven_days_notice(capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        run(
            capsys,
            "funder",
            "terms",
            "add",
            "FUN-001",
            "--from",
            "2026-03-02",
            "--minimum-minutes",
            "900",
            "--notice-days",
            "7",
        )[0]
        == 0
    )
    assert run(capsys, "funder", "notice", "serve", "FUN-001", "--on", "2026-03-02")[0] == 0


def test_the_cli_reports_the_visits_and_their_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    assert (
        run(
            capsys,
            "funder",
            "terms",
            "add",
            "FUN-001",
            "--from",
            "2026-03-02",
            "--minimum-minutes",
            "900",
            "--notice-days",
            "7",
        )[0]
        == 0
    )
    assert run(capsys, "funder", "notice", "serve", "FUN-001", "--on", "2026-03-02")[0] == 0
    assert (
        run(
            capsys,
            "rota",
            "generate",
            "CLI-0001",
            "--from",
            "2026-03-02",
            "--to",
            "2026-03-22",
        )[0]
        == 0
    )
    rows = json_ok(
        capsys, "report", "visit-after-contract", "--from", "2026-03-02", "--to", "2026-03-31"
    )
    assert rows == []
    status, out, _ = run(
        capsys,
        "report",
        "visit-after-contract",
        "--from",
        "2026-03-02",
        "--to",
        "2026-03-31",
        "--csv",
    )
    assert status == 0
    assert out.splitlines()[0] == (
        "visit_id,client_reference,funder_reference,visit_date,ends_on,days_after,state,"
        "minutes_delivered"
    )
