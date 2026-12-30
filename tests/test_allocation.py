"""One transfer, several invoices, and the order the money lands in.

A funder pays the month in one payment. What matters is that the money lands
where the agency's own ageing report says it is owed, in the same order, and that
the awkward cases (a disputed invoice, a short payment, a payment larger than the
debt) behave rather than half-apply.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, disputes, money_reports, payments
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
FIRST_MONDAY = date(2026, 3, 2)


def issued_invoice(database: Database, *, weeks_after: int) -> str:
    """An issued invoice for an hour of care, a week per step, so due dates differ."""
    monday = FIRST_MONDAY + timedelta(days=7 * weeks_after)
    a_visit(database, CLOCK.now(), day_on=monday, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=monday,
        period_end=monday + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database,
        CLOCK,
        number=invoice.number,
        actor="billing",
        issued_on=monday + timedelta(days=7),
    )
    return invoice.number


@pytest.fixture
def two_invoices(database: Database, seeded: None) -> tuple[str, str]:
    return issued_invoice(database, weeks_after=0), issued_invoice(database, weeks_after=1)


def due_of(database: Database, number: str) -> int:
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None
    return billing_store.outstanding(database, invoice.id)


def test_the_oldest_invoice_is_paid_first(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    first, second = two_invoices

    allocations = payments.allocate_payment(
        database, CLOCK, funder_reference="FUN-001", amount_cents=2400, actor="billing"
    )

    assert [row.number for row in allocations] == [first]
    assert [row.amount_cents for row in allocations] == [2400]
    assert due_of(database, first) == 0
    assert due_of(database, second) == 2400


def test_a_payment_that_covers_part_of_the_second_invoice_splits(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    first, second = two_invoices

    allocations = payments.allocate_payment(
        database, CLOCK, funder_reference="FUN-001", amount_cents=3000, actor="billing"
    )

    assert [row.number for row in allocations] == [first, second]
    assert [row.amount_cents for row in allocations] == [2400, 600]
    assert due_of(database, first) == 0
    assert due_of(database, second) == 1800
    assert billing_store.total_outstanding(database) == 1800


def test_the_allocation_follows_the_ageing_order(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    # The ageing report groups by funder and age, so the order it publishes is the
    # bucket order; the allocation has to follow it rather than invent its own.
    ageing = money_reports.ageing(database, as_of=date(2026, 4, 20))
    bucket_total = sum(bucket.due_cents for bucket in ageing)

    allocations = payments.allocate_payment(
        database, CLOCK, funder_reference="FUN-001", amount_cents=2500, actor="billing"
    )

    assert bucket_total == 4800
    assert allocations[0].due_on <= allocations[-1].due_on
    assert [row.amount_cents for row in allocations] == [2400, 100]


def test_disputed_money_is_not_available_to_be_paid(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    first, second = two_invoices
    disputes.open_dispute(
        database, CLOCK, number=first, amount_cents=900, reason="queried", actor="b"
    )

    allocations = payments.allocate_payment(
        database, CLOCK, funder_reference="FUN-001", amount_cents=3900, actor="billing"
    )

    # 900 is out of reach on the first invoice, so its share stops at 1500.
    assert [(row.number, row.amount_cents) for row in allocations] == [
        (first, 1500),
        (second, 2400),
    ]
    assert due_of(database, first) == 0
    with pytest.raises(Exception) as caught:
        payments.allocate_payment(
            database, CLOCK, funder_reference="FUN-001", amount_cents=1, actor="billing"
        )
    assert "nothing is owed" in str(caught.value)


def test_a_payment_larger_than_the_whole_debt_is_refused(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    with pytest.raises(Exception) as caught:
        payments.allocate_payment(
            database, CLOCK, funder_reference="FUN-001", amount_cents=4801, actor="billing"
        )

    assert "larger than the amount owed" in str(caught.value)
    assert billing_store.total_outstanding(database) == 4800


def test_a_funder_with_nothing_owed_cannot_be_paid(database: Database, seeded: None) -> None:
    with pytest.raises(Exception) as caught:
        payments.allocate_payment(
            database, CLOCK, funder_reference="FUN-001", amount_cents=100, actor="billing"
        )

    assert "nothing is owed" in str(caught.value)


def test_each_invoice_keeps_its_own_payment_row(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    first, second = two_invoices

    payments.allocate_payment(
        database, CLOCK, funder_reference="FUN-001", amount_cents=3000, actor="billing"
    )

    for number, amount in ((first, 2400), (second, 600)):
        invoice = billing_store.find_invoice(database, number)
        assert invoice is not None
        rows = payment_store.payments_for(database, invoice.id)
        assert [row.amount_cents for row in rows] == [amount]


def test_the_command_line_reports_what_each_invoice_received(
    database: Database, two_invoices: tuple[str, str], monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    from rotessa.cli.main import main

    monkeypatch.setenv("ROTESSA_DB", str(database.path))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")

    status = main(["invoice", "allocate", "--funder", "FUN-001", "--amount", "30.00", "--json"])
    body = capsys.readouterr().out

    assert status == 0
    assert [row["amount_cents"] for row in __import__("json").loads(body)] == [2400, 600]


def test_money_that_arrives_before_the_due_date_is_still_applied(
    database: Database, two_invoices: tuple[str, str]
) -> None:
    """An early payment is money owed, not money refused for being early."""
    first, _ = two_invoices
    early = date(2026, 3, 1)

    allocations = payments.allocate_payment(
        database,
        CLOCK,
        funder_reference="FUN-001",
        amount_cents=1000,
        actor="billing",
        received_on=early,
    )

    assert [(row.number, row.amount_cents) for row in allocations] == [(first, 1000)]
    assert due_of(database, first) == 1400
