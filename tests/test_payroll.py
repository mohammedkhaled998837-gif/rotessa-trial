"""Pay runs: written once, corrected by voiding, never silently rewritten."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payroll
from rotessa.errors import InputError, RuleError
from rotessa.store import audit as audit_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
PERIOD_END = MONDAY + timedelta(days=6)


def run(database: Database) -> int:
    """Run the fortnight's pay and say how many lines it produced."""
    return len(
        payroll.run_pay(
            database, CLOCK, period_start=MONDAY, period_end=PERIOD_END, actor="payroll"
        )
    )


def void(database: Database, reason: str = "wrong fortnight") -> int:
    """Withdraw the fortnight's pay run."""
    return payroll.void_run(
        database,
        CLOCK,
        period_start=MONDAY,
        period_end=PERIOD_END,
        reason=reason,
        actor="payroll",
    )


def test_a_pay_run_pays_the_completed_visits(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    assert run(database) == 1
    lines = pay_line_store.pay_lines_for_period(
        database, period_start=MONDAY, period_end=PERIOD_END
    )
    assert lines[0].minutes == 60
    assert lines[0].amount_cents == 1_500


def test_the_same_period_cannot_be_paid_twice(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    run(database)
    with pytest.raises(RuleError):
        run(database)


def test_a_void_withdraws_the_run_and_allows_it_again(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    run(database)
    withdrawn = void(database, "wrong fortnight")
    assert withdrawn == 1
    assert (
        pay_line_store.pay_lines_for_period(database, period_start=MONDAY, period_end=PERIOD_END)
        == []
    )
    assert run(database) == 1


def test_a_void_keeps_the_line_and_says_who_withdrew_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    run(database)
    void(database, "wrong fortnight")
    row = database.query_one("SELECT voided_at, voided_by, void_reason FROM pay_lines")
    assert row is not None
    assert row["voided_by"] == "payroll"
    assert row["void_reason"] == "wrong fortnight"
    assert row["voided_at"] is not None


def test_a_void_needs_a_reason(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    run(database)
    with pytest.raises(InputError):
        void(database, "  ")


def test_voiding_a_period_that_was_never_paid_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(RuleError):
        void(database, "nothing there")


def test_a_void_is_written_to_the_audit_trail(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    run(database)
    void(database, "wrong fortnight")
    actions = [entry.action for entry in audit_store.recent(database, limit=5)]
    assert "pay.void" in actions


def test_a_pay_rise_prices_only_the_work_after_it(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    later = MONDAY + timedelta(days=8)
    a_visit(database, CLOCK.now(), day_on=later, minutes=60)
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=MONDAY + timedelta(days=7),
        pay_rate_cents=1_800,
        actor="payroll",
    )
    lines = payroll.run_pay(
        database,
        CLOCK,
        period_start=MONDAY,
        period_end=PERIOD_END + timedelta(days=8),
        actor="payroll",
    )
    # one hour at 15.00 before the rise, one at 18.00 after it
    assert lines[0].amount_cents == 1_500 + 1_800


def test_a_pay_rise_on_a_day_that_has_one_is_refused(database: Database, seeded: None) -> None:
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=MONDAY,
        pay_rate_cents=1_800,
        actor="payroll",
    )
    with pytest.raises(InputError):
        payroll.schedule_rate(
            database,
            CLOCK,
            carer_reference="CAR-001",
            effective_from=MONDAY,
            pay_rate_cents=1_900,
            actor="payroll",
        )
