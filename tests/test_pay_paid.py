"""Paying the carers: what can be recorded, and what cannot be withdrawn.

The rule that matters is money: a run that has left the account is corrected,
not voided. The tests walk that boundary from both sides.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payroll
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 31, 12, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
SUNDAY = date(2026, 3, 8)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def a_run(desk: Database) -> None:
    """One completed visit in the week, then the pay run for that week."""
    a_visit(desk, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    payroll.run_pay(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="billing")


def test_a_run_is_paid_and_the_lines_carry_the_day(desk: Database) -> None:
    a_run(desk)

    count = payroll.mark_paid(
        desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager", reference="BACS-1"
    )

    assert count == 1
    lines = pay_line_store.pay_lines_for_period(desk, period_start=MONDAY, period_end=SUNDAY)
    assert lines[0].paid_on == CLOCK.now().date()
    assert lines[0].payment_reference == "BACS-1"


def test_paying_twice_is_refused(desk: Database) -> None:
    a_run(desk)
    payroll.mark_paid(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager")

    with pytest.raises(RuleError) as caught:
        payroll.mark_paid(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager")

    assert "already paid" in str(caught.value)


def test_a_run_cannot_be_paid_before_its_period_ends(desk: Database) -> None:
    a_run(desk)

    with pytest.raises(InputError) as caught:
        payroll.mark_paid(
            desk,
            CLOCK,
            period_start=MONDAY,
            period_end=SUNDAY,
            actor="manager",
            paid_on=date(2026, 3, 5),
        )

    assert "before its period ends" in str(caught.value)


def test_a_paid_run_cannot_be_voided(desk: Database) -> None:
    a_run(desk)
    payroll.mark_paid(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager")

    with pytest.raises(RuleError) as caught:
        payroll.void_run(
            desk,
            CLOCK,
            period_start=MONDAY,
            period_end=SUNDAY,
            reason="wrong rate",
            actor="billing",
        )

    assert "already been paid" in str(caught.value)


def test_an_unpaid_run_can_still_be_voided(desk: Database) -> None:
    a_run(desk)

    withdrawn = payroll.void_run(
        desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, reason="wrong rate", actor="billing"
    )

    assert withdrawn == 1


def test_a_period_with_no_run_cannot_be_paid(desk: Database) -> None:
    with pytest.raises(RuleError) as caught:
        payroll.mark_paid(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager")

    assert "no live pay run" in str(caught.value)


def test_unpaid_lists_a_run_only_once_it_is_past_the_grace(desk: Database) -> None:
    a_run(desk)

    assert payroll.unpaid_runs(desk, as_of=date(2026, 3, 20)) == []
    assert len(payroll.unpaid_runs(desk, as_of=date(2026, 3, 25))) == 1


def test_a_paid_run_leaves_the_unpaid_list(desk: Database) -> None:
    a_run(desk)
    payroll.mark_paid(desk, CLOCK, period_start=MONDAY, period_end=SUNDAY, actor="manager")

    assert payroll.unpaid_runs(desk, as_of=date(2026, 4, 30)) == []
