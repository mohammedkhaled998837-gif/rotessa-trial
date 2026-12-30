"""Putting a contract's agreed uplift onto the rate it pays.

The uplift lives on the terms and the money lives on the rate schedule, so applying one to
the other is the step that turns an agreement into a price. It is planned first, and the
plan reads the contract as it stands on the day rather than as it was first agreed.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import terms as term_rules
from rotessa.domain import uplift as uplift_rules
from rotessa.errors import InputError
from rotessa.store import rates as rate_store
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date = MONDAY, uplift_bp: int = 250) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=900,
        notice_days=28,
        uplift_bp=uplift_bp,
        note="",
        actor="trial",
    )


def test_the_new_rate_is_the_old_one_raised_by_the_agreed_uplift(database, seeded):
    agree(database)
    plan = uplift_rules.plan_uplift(database, funder_reference="FUN-001", from_day=MONDAY)
    assert plan.old_cents == 2_400
    assert plan.new_cents == 2_460
    assert plan.change_cents == 60


def test_a_penny_that_lands_on_half_rounds_up():
    assert uplift_rules.uplifted_cents(2_401, 250) == 2_461
    assert uplift_rules.uplifted_cents(2_000, 125) == 2_025
    assert uplift_rules.uplifted_cents(1_999, 0) == 1_999


def test_a_contract_with_no_uplift_is_not_replanned(database, seeded):
    agree(database, uplift_bp=0)
    with pytest.raises(InputError) as caught:
        uplift_rules.plan_uplift(database, funder_reference="FUN-001", from_day=MONDAY)
    assert "no uplift" in caught.value.message


def test_a_day_with_no_terms_agreed_is_refused(database, seeded):
    with pytest.raises(InputError):
        uplift_rules.plan_uplift(database, funder_reference="FUN-001", from_day=MONDAY)


def test_applying_it_writes_the_rate_and_the_plan_agrees_with_it(database, seeded):
    agree(database)
    step, rate = uplift_rules.apply_uplift(
        database, CLOCK, funder_reference="FUN-001", from_day=MONDAY, actor="trial"
    )
    assert rate.hourly_rate_cents == step.new_cents == 2_460
    assert rate.effective_from == MONDAY
    assert (
        rate_store.rate_on(database, rate_store.FUNDER_SCHEDULE, "fun_1", MONDAY, fallback_cents=0)
        == 2_460
    )


def test_a_second_uplift_on_the_same_day_is_refused(database, seeded):
    agree(database)
    uplift_rules.apply_uplift(
        database, CLOCK, funder_reference="FUN-001", from_day=MONDAY, actor="trial"
    )
    with pytest.raises(InputError):
        uplift_rules.apply_uplift(
            database, CLOCK, funder_reference="FUN-001", from_day=MONDAY, actor="trial"
        )


def test_the_dry_run_prints_the_rate_and_writes_nothing(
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
            "28",
            "--uplift",
            "2.5",
        )[0]
        == 0
    )
    plan = json_ok(
        capsys, "funder", "terms", "uplift", "FUN-001", "--from", "2026-03-02", "--dry-run"
    )
    assert plan["new_cents"] == 2_460
    assert plan["change_cents"] == 60
    schedule = json_ok(capsys, "funder", "rates", "FUN-001")
    assert all(row["effective_from"] != "2026-03-02" for row in schedule)
    applied = json_ok(capsys, "funder", "terms", "uplift", "FUN-001", "--from", "2026-03-02")
    assert applied["new_cents"] == 2_460
    after = json_ok(capsys, "funder", "rates", "FUN-001")
    assert [row["hourly_rate_cents"] for row in after] == [2_460]
