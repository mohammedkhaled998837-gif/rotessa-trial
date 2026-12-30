"""A contract's rate and its terms on one axis.

A rate that moved while the floor stood still, or terms rewritten without the price following,
is the thing the two records only show together.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import contract_timeline as timeline_rules
from rotessa.domain import parties, rates
from rotessa.domain import terms as term_rules
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date, minutes: int = 900) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=minutes,
        notice_days=28,
        uplift_bp=250,
        note="",
        actor="trial",
    )


def reprice(database, *, start: date, cents: int) -> None:
    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=parties.require_funder(database, "FUN-001"),
        effective_from=start,
        hourly_rate_cents=cents,
        actor="trial",
        note="annual",
    )


def test_the_timeline_interleaves_rate_and_terms_oldest_first(database, seeded):
    agree(database, start=MONDAY)
    reprice(database, start=date(2026, 4, 1), cents=2_600)
    agree(database, start=date(2026, 5, 1), minutes=1_200)
    timeline = timeline_rules.contract_timeline(database, funder_reference="FUN-001")
    assert [(entry.day, entry.kind) for entry in timeline.entries] == [
        (MONDAY, "terms"),
        (date(2026, 4, 1), "rate"),
        (date(2026, 5, 1), "terms"),
    ]
    assert timeline.entries[1].detail == "26.00 an hour (annual)"


def test_a_rate_that_moved_after_the_terms_leaves_the_terms_stale(database, seeded):
    agree(database, start=MONDAY)
    reprice(database, start=date(2026, 4, 1), cents=2_600)
    timeline = timeline_rules.contract_timeline(database, funder_reference="FUN-001")
    assert timeline.last_rate_day == date(2026, 4, 1)
    assert timeline.last_terms_day == MONDAY
    assert timeline.stale_side == "terms"


def test_terms_rewritten_after_the_rate_leave_the_rate_stale(database, seeded):
    reprice(database, start=MONDAY, cents=2_500)
    agree(database, start=date(2026, 4, 1))
    timeline = timeline_rules.contract_timeline(database, funder_reference="FUN-001")
    assert timeline.stale_side == "rate"


def test_a_contract_with_only_one_side_on_record_has_no_stale_side(database, seeded):
    agree(database, start=MONDAY)
    timeline = timeline_rules.contract_timeline(database, funder_reference="FUN-001")
    assert timeline.last_rate_day is None
    assert timeline.stale_side is None


def test_a_contract_with_nothing_on_the_record_is_an_empty_timeline(database, seeded):
    timeline = timeline_rules.contract_timeline(database, funder_reference="FUN-001")
    assert timeline.entries == ()
    assert timeline.stale_side is None


def test_an_unknown_contract_is_refused(database, seeded):
    from rotessa.errors import InputError

    with pytest.raises(InputError):
        timeline_rules.contract_timeline(database, funder_reference="FUN-404")


def test_the_cli_prints_the_timeline(capsys: pytest.CaptureFixture[str], desk: str) -> None:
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
        )[0]
        == 0
    )
    assert (
        run(
            capsys,
            "funder",
            "rate",
            "FUN-001",
            "--from",
            "2026-04-01",
            "--rate",
            "26.00",
            "--note",
            "annual",
        )[0]
        == 0
    )
    body = json_ok(capsys, "funder", "terms", "timeline", "FUN-001")
    assert [entry["kind"] for entry in body["entries"]] == ["terms", "rate"]
    assert body["stale_side"] == "terms"
    status, out, _ = run(capsys, "funder", "terms", "timeline", "FUN-001")
    assert status == 0
    assert "the terms has not moved" in out
