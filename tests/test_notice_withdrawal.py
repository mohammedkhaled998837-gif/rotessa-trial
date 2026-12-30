"""Withdrawing a notice that was served in error.

The notice stays on the record and the withdrawal is written beside it, so the contract stops
counting as ending everywhere at once rather than in whichever places somebody remembered.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import notice as notice_rules
from rotessa.domain import terms as term_rules
from rotessa.errors import InputError
from rotessa.store import notices as notice_store
from tests.cli_harness import json_ok, run, seed

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def serve(database, *, notice_days: int = 7) -> None:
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


def test_withdrawing_clears_the_end_day_the_contract_was_working_to(database, seeded):
    serve(database)
    assert notice_store.ends_by_funder(database) == {"fun_1": date(2026, 3, 9)}
    notice_rules.withdraw_notice(
        database, funder_reference="FUN-001", withdrawn_on=date(2026, 3, 4), actor="trial"
    )
    assert notice_store.ends_by_funder(database) == {}
    assert notice_store.latest(database, "fun_1") is None


def test_the_withdrawn_notice_stays_on_the_record(database, seeded):
    serve(database)
    notice_rules.withdraw_notice(
        database, funder_reference="FUN-001", withdrawn_on=date(2026, 3, 4), actor="trial"
    )
    history = notice_store.for_funder(database, "fun_1")
    assert len(history) == 1
    assert history[0].withdrawn
    assert history[0].withdrawn_on == date(2026, 3, 4)
    assert history[0].withdrawn_by == "trial"


def test_a_withdrawn_contract_is_no_longer_ending(database, seeded):
    serve(database)
    notice_rules.withdraw_notice(
        database, funder_reference="FUN-001", withdrawn_on=date(2026, 3, 4), actor="trial"
    )
    assert notice_rules.ending_contracts(database, start=MONDAY, end=date(2026, 4, 30)) == ()


def test_withdrawing_nothing_is_refused(database, seeded):
    with pytest.raises(InputError) as caught:
        notice_rules.withdraw_notice(
            database, funder_reference="FUN-001", withdrawn_on=MONDAY, actor="trial"
        )
    assert "no notice to withdraw" in caught.value.message


def test_withdrawing_before_the_notice_was_served_is_refused(database, seeded):
    serve(database)
    with pytest.raises(InputError):
        notice_rules.withdraw_notice(
            database, funder_reference="FUN-001", withdrawn_on=date(2026, 2, 27), actor="trial"
        )


def test_a_contract_can_be_served_again_after_a_withdrawal(database, seeded):
    serve(database)
    notice_rules.withdraw_notice(
        database, funder_reference="FUN-001", withdrawn_on=date(2026, 3, 4), actor="trial"
    )
    again = notice_rules.serve_notice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        served_on=date(2026, 3, 5),
        note="served properly this time",
        actor="trial",
    )
    assert again.ends_on == date(2026, 3, 12)
    assert notice_store.ends_by_funder(database) == {"fun_1": date(2026, 3, 12)}


def test_the_cli_withdraws_and_lists_the_history(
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
    withdrawn = json_ok(capsys, "funder", "notice", "withdraw", "FUN-001", "--on", "2026-03-04")
    assert withdrawn["withdrawn_on"] == "2026-03-04"
    listed = json_ok(capsys, "funder", "notice", "list", "FUN-001")
    assert listed[0]["withdrawn_by"] is not None
    status, out, _ = run(capsys, "funder", "notice", "list", "FUN-001")
    assert status == 0
    assert "withdrawn" in out
