"""What a week under the floor is worth.

A funder that agrees a floor pays for those minutes whether or not they were delivered, so the
shortfall is money the contract allows. Each week is priced at the rate in force on the day it
started, and the total is the sum of the weeks.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import floor_topup as topup_rules
from rotessa.domain import terms as term_rules
from rotessa.specs.enums import VisitState
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date = MONDAY, minutes: int = 120) -> None:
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


def test_minutes_are_priced_at_the_hourly_rate_rounded_half_up():
    assert topup_rules.price_minutes(60, 2_400) == 2_400
    assert topup_rules.price_minutes(30, 2_400) == 1_200
    assert topup_rules.price_minutes(1, 1_000) == 17
    assert topup_rules.price_minutes(0, 2_400) == 0


def test_a_short_week_is_worth_its_shortfall_at_the_rate(database, seeded):
    agree(database, minutes=120)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=30, state=VisitState.COMPLETED)
    report = topup_rules.floor_topup(database, start=MONDAY, end=MONDAY)
    assert report.weeks == 1
    assert report.rows[0].shortfall_minutes == 90
    assert report.rows[0].rate_cents == 2_400
    assert report.rows[0].value_cents == 3_600
    assert report.value_cents == 3_600


def test_a_week_that_met_its_floor_is_not_in_the_report(database, seeded):
    agree(database, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=90, state=VisitState.COMPLETED)
    report = topup_rules.floor_topup(database, start=MONDAY, end=MONDAY)
    assert report.rows == ()
    assert report.value_cents == 0


def test_each_week_is_priced_at_the_rate_in_force_when_it_started(database, seeded):
    agree(database, minutes=120)
    from rotessa.domain import parties, rates

    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=parties.require_funder(database, "FUN-001"),
        effective_from=date(2026, 3, 9),
        hourly_rate_cents=3_000,
        actor="trial",
    )
    report = topup_rules.floor_topup(database, start=MONDAY, end=date(2026, 3, 15))
    priced = {row.week_start: row.rate_cents for row in report.rows}
    assert priced == {MONDAY: 2_400, date(2026, 3, 9): 3_000}


def test_a_window_before_any_terms_is_empty(database, seeded):
    agree(database, start=date(2026, 4, 6), minutes=120)
    report = topup_rules.floor_topup(database, start=MONDAY, end=date(2026, 3, 15))
    assert report.rows == ()


def test_the_cli_prints_the_report_and_its_file(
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
    rows = json_ok(capsys, "report", "floor-topup", "--from", "2026-03-02", "--to", "2026-03-08")
    assert [row["funder_reference"] for row in rows] == ["FUN-001"]
    assert rows[0]["shortfall_minutes"] == 120
    assert rows[0]["value_cents"] == 4_800
    status, out, _ = run(
        capsys, "report", "floor-topup", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )
    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,week_start,shortfall_minutes,rate_cents,value_cents"
    )
