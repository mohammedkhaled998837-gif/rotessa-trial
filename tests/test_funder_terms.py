"""The terms a funder contract is agreed on.

A contract carries a weekly floor, a notice period and an uplift as well as a rate.
The floor is what a week is measured against, so the tests here are about which set of
terms is in force on a day and whether a week of delivered care cleared the floor.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import terms as term_rules
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import terms as term_store
from tests.cli_harness import json_ok, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(
    database,
    *,
    start: date = MONDAY,
    minutes: int = 900,
    notice: int = 28,
    uplift_bp: int = 250,
    note: str = "2026/27 contract",
):
    return term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=minutes,
        notice_days=notice,
        uplift_bp=uplift_bp,
        note=note,
        actor="trial",
    )


def test_agreed_terms_are_in_force_from_their_day(database, seeded):
    agree(database)
    in_force = term_store.terms_on(database, "fun_1", MONDAY)
    assert in_force is not None
    assert in_force.minimum_weekly_minutes == 900
    assert in_force.minimum_weekly_hours == 15
    assert in_force.notice_days == 28
    assert in_force.uplift_bp == 250


def test_a_renegotiation_changes_the_terms_after_its_day_only(database, seeded):
    agree(database)
    agree(database, start=date(2026, 6, 1), minutes=1200, notice=56, uplift_bp=300)
    before = term_store.terms_on(database, "fun_1", date(2026, 5, 31))
    after = term_store.terms_on(database, "fun_1", date(2026, 6, 1))
    assert before is not None
    assert after is not None
    assert before.minimum_weekly_minutes == 900
    assert after.minimum_weekly_minutes == 1200
    assert after.notice_days == 56


def test_two_sets_of_terms_cannot_start_on_the_same_day(database, seeded):
    agree(database)
    with pytest.raises(InputError) as caught:
        agree(database, minutes=1_000)
    assert "already has terms" in caught.value.message


def test_a_negative_floor_or_notice_is_refused(database, seeded):
    with pytest.raises(InputError):
        agree(database, minutes=-1)
    with pytest.raises(InputError):
        agree(database, notice=-1)
    assert term_store.for_funder(database, "fun_1") == []


def test_a_week_is_measured_against_the_floor_it_started_in(database, seeded):
    agree(database, minutes=120)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 4), minutes=30, state=VisitState.COMPLETED)
    headroom = term_rules.week_headroom(database, funder_reference="FUN-001", week_start=MONDAY)
    assert headroom.delivered_minutes == 90
    assert headroom.shortfall_minutes == 30
    assert not headroom.met


def test_a_week_that_clears_the_floor_reports_no_shortfall(database, seeded):
    agree(database, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=90, state=VisitState.COMPLETED)
    headroom = term_rules.week_headroom(database, funder_reference="FUN-001", week_start=MONDAY)
    assert headroom.met
    assert headroom.shortfall_minutes == 0


def test_a_week_with_no_terms_agreed_is_refused(database, seeded):
    with pytest.raises(InputError):
        term_rules.week_headroom(database, funder_reference="FUN-001", week_start=MONDAY)


def test_notice_moves_the_earliest_end_by_the_days_the_contract_owes(database, seeded):
    agree(database, notice=28)
    window = term_rules.notice_window(
        database, funder_reference="FUN-001", from_day=date(2026, 3, 10)
    )
    assert window.notice_days == 28
    assert window.earliest_end == date(2026, 4, 7)


def test_the_cli_agrees_terms_and_reads_the_week_back(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    added = json_ok(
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
        "--uplift",
        "2.5",
    )
    assert added["minimum_weekly_minutes"] == 120
    assert added["uplift_bp"] == 250
    shown = json_ok(capsys, "funder", "terms", "show", "FUN-001", "--on", "2026-03-02")
    assert shown["notice_days"] == 28
    headroom = json_ok(capsys, "funder", "terms", "headroom", "FUN-001", "--week", "2026-03-02")
    assert headroom["minimum_minutes"] == 120
    assert headroom["shortfall_minutes"] == 120
    assert headroom["met"] is False
