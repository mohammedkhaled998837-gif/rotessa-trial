"""Credit notes reduce the claim, not the payment, and always say why."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import InvoiceState
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def credit(
    database: Database, number: str, amount_cents: int, reason: str = "period queried"
) -> Invoice:
    """Raise one credit note against an invoice."""
    return payments.credit_invoice(
        database,
        CLOCK,
        number=number,
        amount_cents=amount_cents,
        reason=reason,
        actor="billing",
    )


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """One issued invoice for 105 minutes of care, 42.00."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=45)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing")
    return invoice.number


def test_a_credit_reduces_what_the_invoice_asks_for(database: Database, issued: str) -> None:
    credited = credit(database, issued, 1_200, "one visit recorded twice")
    assert credited.credited_cents == 1_200
    assert credited.state is InvoiceState.PART_PAID
    assert payments.credits_for(database, issued)[0].reason == "one visit recorded twice"


def test_a_credit_that_clears_the_invoice_settles_it(database: Database, issued: str) -> None:
    credited = payments.credit_invoice(
        database, CLOCK, number=issued, amount_cents=4_200, reason="period queried", actor="billing"
    )
    assert credited.credited_cents == 4_200
    assert credited.state is InvoiceState.PAID


def test_a_credit_larger_than_the_balance_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(RuleError):
        payments.credit_invoice(
            database, CLOCK, number=issued, amount_cents=5_000, reason="too much", actor="billing"
        )


def test_a_credit_needs_a_reason(database: Database, issued: str) -> None:
    with pytest.raises(InputError):
        payments.credit_invoice(
            database, CLOCK, number=issued, amount_cents=100, reason="   ", actor="billing"
        )


def test_a_credit_must_be_positive(database: Database, issued: str) -> None:
    with pytest.raises(InputError):
        payments.credit_invoice(
            database, CLOCK, number=issued, amount_cents=0, reason="nothing", actor="billing"
        )


def test_a_settled_invoice_cannot_be_credited(database: Database, issued: str) -> None:
    payments.record_payment(database, CLOCK, number=issued, amount_cents=4_200, actor="billing")
    with pytest.raises(RuleError):
        payments.credit_invoice(
            database, CLOCK, number=issued, amount_cents=100, reason="late", actor="billing"
        )


def test_a_draft_cannot_be_credited(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    with pytest.raises(RuleError):
        payments.credit_invoice(
            database,
            CLOCK,
            number=invoice.number,
            amount_cents=100,
            reason="early",
            actor="billing",
        )


def test_credits_are_listed_for_the_period_they_were_issued_in(
    database: Database, issued: str
) -> None:
    payments.credit_invoice(
        database, CLOCK, number=issued, amount_cents=600, reason="goodwill", actor="billing"
    )
    found = credit_store.between(database, start=MONDAY, end=MONDAY + timedelta(days=30))
    assert len(found) == 1
    assert found[0].amount_cents == 600
