"""Every contract's week against the floor its terms set.

The report reads the terms in force at the start of the week, so a renegotiated contract is
judged against what it owed then, and it counts delivered minutes rather than booked ones,
because a floor is about care that happened.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contract_week as week_rules
from rotessa.domain import terms as term_rules
from rotessa.specs.enums import VisitState
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date = MONDAY, minutes: int) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=minutes,
        notice_days=28,
        uplift_bp=0,
        note="",
        actor="trial",
    )


def test_a_week_under_the_floor_is_reported_short(database, seeded):
    agree(database, minutes=120)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=45, state=VisitState.COMPLETED)
    report = week_rules.contract_week(database, week_start=MONDAY)
    assert [row.funder_reference for row in report.rows] == ["FUN-001"]
    assert report.rows[0].delivered_minutes == 45
    assert report.rows[0].shortfall_minutes == 75
    assert report.shortfall_minutes == 75
    assert len(report.short) == 1


def test_a_week_over_the_floor_reports_nothing_short(database, seeded):
    agree(database, minutes=30)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    report = week_rules.contract_week(database, week_start=MONDAY)
    assert report.rows[0].met
    assert report.shortfall_minutes == 0
    assert report.short == ()


def test_a_planned_visit_does_not_count_towards_the_floor(database, seeded):
    agree(database, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.PLANNED)
    report = week_rules.contract_week(database, week_start=MONDAY)
    assert report.rows[0].delivered_minutes == 0
    assert report.rows[0].shortfall_minutes == 60


def test_a_week_before_any_terms_is_not_reported(database, seeded):
    agree(database, start=date(2026, 4, 6), minutes=60)
    report = week_rules.contract_week(database, week_start=MONDAY)
    assert report.rows == ()


def test_the_week_is_judged_against_the_terms_in_force_then(database, seeded):
    agree(database, minutes=120)
    agree(database, start=date(2026, 4, 6), minutes=600)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=150, state=VisitState.COMPLETED)
    march = week_rules.contract_week(database, week_start=MONDAY)
    april = week_rules.contract_week(database, week_start=date(2026, 4, 6))
    assert march.rows[0].minimum_minutes == 120
    assert march.rows[0].met
    assert april.rows[0].minimum_minutes == 600
    assert april.rows[0].shortfall_minutes == 600


def test_visits_after_the_week_do_not_fill_it(database, seeded):
    agree(database, minutes=60)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 9), minutes=90, state=VisitState.COMPLETED)
    report = week_rules.contract_week(database, week_start=MONDAY)
    assert report.rows[0].delivered_minutes == 0


def test_the_cli_prints_the_week_and_its_file(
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
            "120",
            "--notice-days",
            "28",
        )[0]
        == 0
    )
    rows = json_ok(capsys, "report", "contract-week", "--week", "2026-03-02")
    assert rows[0]["funder_reference"] == "FUN-001"
    assert rows[0]["minimum_minutes"] == 120
    assert rows[0]["shortfall_minutes"] == 120
    status, out, _ = run(capsys, "report", "contract-week", "--week", "2026-03-02", "--csv")
    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,funder_name,week_start,minimum_minutes,delivered_minutes,"
        "shortfall_minutes"
    )
