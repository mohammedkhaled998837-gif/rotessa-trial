"""One contract read whole, for the morning somebody decides whether to renew it.

The review is a read that puts the terms, the rate, the weeks against the floor, the arrears and
the notice in one place, all as of the same morning, so the figures cannot disagree.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contract_review as review_rules
from rotessa.domain import terms as term_rules
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date = MONDAY, minutes: int = 120, notice: int = 28) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=minutes,
        notice_days=notice,
        uplift_bp=250,
        note="",
        actor="trial",
    )


def test_the_review_reads_the_contract_as_it_stands_that_morning(database, seeded):
    agree(database)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    review = review_rules.review_contract(
        database, funder_reference="FUN-001", as_of=MONDAY, weeks=1
    )
    assert review.terms is not None
    assert review.terms.minimum_weekly_minutes == 120
    assert review.rate_cents == 2_400
    assert review.weeks_reviewed == 1
    assert review.weeks[0].delivered_minutes == 60
    assert review.weeks_short == 1
    assert review.shortfall_minutes == 60
    assert review.earliest_end == date(2026, 3, 30)


def test_a_contract_with_no_terms_says_so_rather_than_guessing(database, seeded):
    review = review_rules.review_contract(
        database, funder_reference="FUN-001", as_of=MONDAY, weeks=2
    )
    assert review.terms is None
    assert review.weeks == ()
    assert review.earliest_end is None


def test_the_window_counts_whole_weeks_back_from_the_morning(database, seeded):
    agree(database, start=date(2026, 2, 23), minutes=60)
    a_visit(database, CLOCK.now(), day_on=date(2026, 2, 23), minutes=90, state=VisitState.COMPLETED)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=30, state=VisitState.COMPLETED)
    review = review_rules.review_contract(
        database, funder_reference="FUN-001", as_of=date(2026, 3, 5), weeks=2
    )
    assert [week.week_start for week in review.weeks] == [date(2026, 2, 23), MONDAY]
    assert review.weeks[0].met
    assert not review.weeks[1].met
    assert review.weeks_short == 1


def test_a_review_of_no_weeks_is_refused(database, seeded):
    with pytest.raises(InputError):
        review_rules.review_contract(database, funder_reference="FUN-001", as_of=MONDAY, weeks=0)


def test_the_cli_prints_the_review_and_its_json(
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
            "--uplift",
            "2.5",
        )[0]
        == 0
    )
    review = json_ok(capsys, "funder", "terms", "review", "FUN-001", "--as-of", "2026-03-05")
    assert review["funder_reference"] == "FUN-001"
    assert review["minimum_weekly_minutes"] == 120
    assert review["weeks_reviewed"] == 1
    assert review["earliest_end"] == "2026-04-02"
    status, out, _ = run(capsys, "funder", "terms", "review", "FUN-001", "--as-of", "2026-03-05")
    assert status == 0
    assert "floor 120 minutes a week" in out
