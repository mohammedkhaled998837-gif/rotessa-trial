"""Billing and pay read the same visits, and the funding cap is weekly."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, funding, payments, payroll
from rotessa.domain import visits as visit_service
from rotessa.errors import InputError, RuleError, TransitionError
from rotessa.specs.enums import (
    PaymentMethod,
    VisitState,
)
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Visit
from tests.factories import a_visit as a_completed_visit
from tests.factories import seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def build(database: Database, *, days: int = 6) -> Invoice:
    """Build the funder's invoice for a period starting on the fixture Monday."""
    return billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=days),
        actor="billing",
    )


def test_charge_rounds_half_away_from_zero() -> None:
    assert funding.charge_for(60, 2_400) == 2_400
    assert funding.charge_for(30, 2_400) == 1_200
    assert funding.charge_for(1, 2_400) == 40
    assert funding.charge_for(1, 2_500) == 42


def test_charge_refuses_negative_inputs() -> None:
    with pytest.raises(InputError):
        funding.charge_for(-1, 100)
    with pytest.raises(InputError):
        funding.charge_for(10, -100)


def test_invoice_prices_completed_visits_at_the_funder_rate(
    database: Database, seeded: None
) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = build(database)
    assert invoice.minutes_billed == 60
    assert invoice.total_cents == 2_400
    assert invoice.number == "INV-2026-00001"


def test_unfunded_minutes_are_reported_not_trimmed(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=120)
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=1), minutes=60)
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=2), minutes=60)
    invoice = build(database)
    lines = billing_store.lines_for(database, invoice.id)
    assert invoice.minutes_billed == 120
    assert invoice.total_cents == 4_800
    assert [line.funded for line in lines] == [True, False]
    assert lines[1].minutes == 60
    assert lines[1].amount_cents == 0


def test_the_cap_applies_per_week_not_per_period(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=120)
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=90)
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=7), minutes=90)
    invoice = build(database, days=13)
    assert invoice.minutes_billed == 180


def test_a_period_cannot_be_invoiced_twice(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    with pytest.raises(RuleError):
        billing.build_invoice(
            database,
            CLOCK,
            funder_reference="FUN-001",
            period_start=MONDAY,
            period_end=MONDAY,
            actor="billing",
        )


def test_an_empty_period_cannot_be_invoiced(database: Database, seeded: None) -> None:
    with pytest.raises(RuleError):
        billing.build_invoice(
            database,
            CLOCK,
            funder_reference="FUN-001",
            period_start=MONDAY,
            period_end=MONDAY,
            actor="billing",
        )


def test_issuing_sets_the_due_date_from_the_funder_terms(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    issued = billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=MONDAY
    )
    assert issued.due_on == MONDAY + timedelta(days=30)
    assert issued.state.value == "issued"


def test_a_payment_cannot_exceed_what_is_owed(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing")
    with pytest.raises(RuleError):
        payments.record_payment(
            database, CLOCK, number=invoice.number, amount_cents=2_401, actor="cashier"
        )


def test_a_part_payment_leaves_the_invoice_part_paid(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing")
    partial = payments.record_payment(
        database, CLOCK, number=invoice.number, amount_cents=1_000, actor="cashier"
    )
    assert partial.state.value == "part_paid"
    settled = payments.record_payment(
        database,
        CLOCK,
        number=invoice.number,
        amount_cents=1_400,
        actor="cashier",
        method=PaymentMethod.CARD,
    )
    assert settled.state.value == "paid"
    assert billing_store.outstanding(database, settled.id) == 0


def test_a_paid_invoice_cannot_be_voided(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing")
    payments.record_payment(
        database, CLOCK, number=invoice.number, amount_cents=2_400, actor="cashier"
    )
    with pytest.raises(RuleError):
        payments.void_invoice(
            database, CLOCK, number=invoice.number, actor="manager", reason="mistake"
        )


def test_pay_lines_pay_delivered_minutes(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=90)
    lines = payroll.run_pay(
        database, CLOCK, period_start=MONDAY, period_end=MONDAY + timedelta(days=6), actor="payroll"
    )
    assert len(lines) == 1
    assert lines[0].minutes == 90
    assert lines[0].amount_cents == 2_250


def test_a_pay_period_cannot_be_run_twice(database: Database, seeded: None) -> None:
    a_completed_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    payroll.run_pay(database, CLOCK, period_start=MONDAY, period_end=MONDAY, actor="payroll")
    with pytest.raises(RuleError):
        payroll.run_pay(database, CLOCK, period_start=MONDAY, period_end=MONDAY, actor="payroll")


def test_a_completed_visit_needs_minutes_and_moves_once(database: Database, seeded: None) -> None:
    now = CLOCK.now()
    visit = Visit(
        id="vis_life",
        client_id="cli_1",
        plan_visit_id=None,
        carer_id="car_1",
        visit_date=MONDAY,
        window_start_minute=540,
        window_end_minute=600,
        duration_minutes=60,
        task="personal care",
        required_skill=None,
        state=VisitState.ASSIGNED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=now,
        updated_at=now,
    )
    visit_store.insert(database, visit)
    with pytest.raises(RuleError, match="scheduled day"):
        visit_service.start(database, CLOCK, visit_id=visit.id, actor="carer")
    visit_service.start(
        database, CLOCK, visit_id=visit.id, actor="carer", at=now.replace(day=2, hour=9)
    )
    completed = visit_service.complete(
        database, CLOCK, visit_id=visit.id, actor="carer", minutes_delivered=45
    )
    assert completed.state is VisitState.COMPLETED
    assert completed.minutes_delivered == 45
    with pytest.raises(TransitionError):
        visit_service.miss(database, CLOCK, visit_id=visit.id, actor="carer", reason="late")


def test_a_missed_visit_needs_a_reason(database: Database, seeded: None) -> None:
    now = CLOCK.now()
    visit = Visit(
        id="vis_miss",
        client_id="cli_1",
        plan_visit_id=None,
        carer_id="car_1",
        visit_date=MONDAY,
        window_start_minute=540,
        window_end_minute=600,
        duration_minutes=60,
        task="personal care",
        required_skill=None,
        state=VisitState.ASSIGNED,
        started_at=None,
        completed_at=None,
        minutes_delivered=None,
        outcome_note=None,
        created_at=now,
        updated_at=now,
    )
    visit_store.insert(database, visit)
    with pytest.raises(InputError):
        visit_service.miss(database, CLOCK, visit_id=visit.id, actor="carer", reason="  ")
    missed = visit_service.miss(
        database, CLOCK, visit_id=visit.id, actor="carer", reason="carer sickness"
    )
    assert missed.state is VisitState.MISSED
    assert missed.outcome_note == "carer sickness"
