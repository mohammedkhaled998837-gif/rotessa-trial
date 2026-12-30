"""Notice served on a contract, and what is still booked after it ends.

The terms carry the notice period; serving it starts the clock. The end day is written with the
notice, so renegotiating afterwards cannot move a contract that is already ending.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import notice as notice_rules
from rotessa.domain import terms as term_rules
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import notices as notice_store
from tests.cli_harness import json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def agree(database, *, start: date = MONDAY, notice: int = 28) -> None:
    term_rules.agree_terms(
        database,
        CLOCK,
        funder_reference="FUN-001",
        effective_from=start,
        minimum_weekly_minutes=900,
        notice_days=notice,
        uplift_bp=0,
        note="",
        actor="trial",
    )


def test_the_contract_ends_the_notice_period_after_the_day_it_was_served(database, seeded):
    agree(database, notice=28)
    notice = notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="trial"
    )
    assert notice.notice_days == 28
    assert notice.ends_on == date(2026, 3, 30)


def test_notice_on_a_contract_with_no_terms_is_refused(database, seeded):
    with pytest.raises(InputError):
        notice_rules.serve_notice(
            database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="k"
        )


def test_serving_notice_twice_while_one_is_running_is_refused(database, seeded):
    agree(database)
    notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="k"
    )
    with pytest.raises(InputError) as caught:
        notice_rules.serve_notice(
            database,
            CLOCK,
            funder_reference="FUN-001",
            served_on=date(2026, 3, 10),
            note="",
            actor="k",
        )
    assert "already ending" in caught.value.message


def test_a_renegotiated_notice_period_does_not_move_a_contract_already_ending(database, seeded):
    agree(database, notice=28)
    notice = notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="k"
    )
    agree(database, start=date(2026, 3, 3), notice=90)
    latest = notice_store.latest(database, "fun_1")
    assert latest is not None
    assert latest.ends_on == notice.ends_on == date(2026, 3, 30)


def test_the_report_names_the_care_still_booked_after_the_contract_ends(database, seeded):
    agree(database, notice=7)
    notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="k"
    )
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 10), minutes=60, state=VisitState.COMPLETED)
    rows = notice_rules.ending_contracts(database, start=MONDAY, end=date(2026, 4, 30))
    assert len(rows) == 1
    assert rows[0].ends_on == date(2026, 3, 9)
    assert rows[0].visits_after == 1
    assert rows[0].clients == 1


def test_a_window_with_no_ending_contract_is_empty(database, seeded):
    agree(database)
    notice_rules.serve_notice(
        database, CLOCK, funder_reference="FUN-001", served_on=MONDAY, note="", actor="k"
    )
    assert notice_rules.ending_contracts(database, start=MONDAY, end=date(2026, 3, 10)) == ()


def test_the_cli_serves_notice_and_lists_it(capsys: pytest.CaptureFixture[str], desk: str) -> None:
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
    served = json_ok(capsys, "funder", "notice", "serve", "FUN-001", "--on", "2026-03-02")
    assert served["ends_on"] == "2026-03-30"
    listed = json_ok(capsys, "funder", "notice", "list", "FUN-001")
    assert [row["notice_days"] for row in listed] == [28]
    ending = json_ok(
        capsys, "report", "contracts-ending", "--from", "2026-03-01", "--to", "2026-04-30"
    )
    assert [row["funder_reference"] for row in ending] == ["FUN-001"]
