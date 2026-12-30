"""The same bank line keyed twice is one transfer, not two.

A duplicate payment credits an invoice twice, and the funder has paid once. report payment-duplicate
finds them after the money has been counted; the desk is refused at the moment of the second keying.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments
from rotessa.errors import RuleError
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 20, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
RECEIVED = date(2026, 3, 16)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for one visit, with the money outstanding."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def test_the_same_line_keyed_twice_is_refused(database: Database, issued: str) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=2_400,
        received_on=RECEIVED,
        reference="BACS-77",
        actor="sam",
    )

    with pytest.raises(RuleError) as caught:
        payments.record_payment(
            database,
            CLOCK,
            number=issued,
            amount_cents=2_400,
            received_on=RECEIVED,
            reference="BACS-77",
            actor="sam",
        )

    assert "already recorded" in caught.value.message


def test_two_transfers_of_the_same_amount_on_one_day_are_two_payments(
    database: Database, issued: str
) -> None:
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1_200,
        received_on=RECEIVED,
        reference="BACS-77",
        actor="sam",
    )
    payments.record_payment(
        database,
        CLOCK,
        number=issued,
        amount_cents=1_200,
        received_on=RECEIVED,
        reference="BACS-78",
        actor="sam",
    )

    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None
    assert billing_store.outstanding(database, invoice.id) == 0
