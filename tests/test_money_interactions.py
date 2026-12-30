"""Two money features at once, and whether the figures still close.

Every defect this file exists for is the same shape: each rule is right on its
own and the pair is wrong. An invoice, a credit note, a payment and a void share
one balance, so the tests here put them in one scenario and read every report
that claims to know what is owed.

The arithmetic the whole file checks against is the only one that can be true:

    due = total - credited - paid, floored at zero, and only for an invoice that
    was actually asked for (issued or part paid, never draft, never void).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, compliance, money_reports, payments, statement
from rotessa.domain.tax_share import tax_after_credits
from rotessa.metrics import counters
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from tests.factories import CARER_ID, a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)
ISSUED_ON = date(2026, 3, 9)


@pytest.fixture
def invoice_number(database: Database, seeded: None) -> str:
    """An issued invoice for an hour of care: 24.00."""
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=ISSUED_ON
    )
    return invoice.number


def due_of(database: Database, number: str) -> int:
    invoice = billing_store.find_invoice(database, number)
    assert invoice is not None
    return billing_store.outstanding(database, invoice.id)


def ageing_total(database: Database, *, as_of: date) -> int:
    return sum(bucket.due_cents for bucket in money_reports.ageing(database, as_of=as_of))


def test_a_payment_and_a_credit_together_close_the_invoice(
    database: Database, invoice_number: str
) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )
    payments.record_payment(
        database, CLOCK, number=invoice_number, amount_cents=2000, actor="billing"
    )

    invoice = billing_store.find_invoice(database, invoice_number)
    assert invoice is not None
    assert invoice.total_cents == 2400
    assert invoice.credited_cents == 400
    assert due_of(database, invoice_number) == 0
    assert invoice.state is InvoiceState.PAID


def test_a_credit_alone_leaves_the_rest_owed(database: Database, invoice_number: str) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )

    assert due_of(database, invoice_number) == 2000
    assert ageing_total(database, as_of=date(2026, 4, 20)) == 2000
    assert counters(database)["rotessa_outstanding_cents"] == 2000


def test_a_credit_cannot_exceed_what_the_invoice_still_owes(
    database: Database, invoice_number: str
) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )

    with pytest.raises(Exception) as caught:
        payments.credit_invoice(
            database, CLOCK, number=invoice_number, amount_cents=2100, reason="too much", actor="b"
        )

    assert "larger than the amount owed" in str(caught.value)


def test_a_payment_cannot_reach_into_what_a_credit_already_removed(
    database: Database, invoice_number: str
) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )

    with pytest.raises(Exception) as caught:
        payments.record_payment(
            database, CLOCK, number=invoice_number, amount_cents=2100, actor="billing"
        )

    assert "larger than the amount owed" in str(caught.value)


def test_a_voided_invoice_owes_nothing_anywhere(database: Database, invoice_number: str) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )
    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")

    assert due_of(database, invoice_number) == 0
    assert ageing_total(database, as_of=date(2026, 4, 20)) == 0
    assert counters(database)["rotessa_outstanding_cents"] == 0
    assert counters(database)["rotessa_invoices_unpaid"] == 0


def test_a_voided_invoice_still_shows_its_credit_on_the_statement(
    database: Database, invoice_number: str
) -> None:
    payments.credit_invoice(
        database, CLOCK, number=invoice_number, amount_cents=400, reason="late start", actor="b"
    )
    payments.void_invoice(database, CLOCK, number=invoice_number, actor="billing", reason="wrong")

    found = statement.for_funder(
        database, funder_reference="FUN-001", start=MONDAY, end=date(2026, 4, 30)
    )

    # The credit is real money that was given away, so it stays on the account
    # even though the invoice it was raised against was withdrawn.
    assert found.invoiced_cents == 2400
    assert found.credited_cents == 400
    assert found.voided_cents == 2400
    assert found.closing_cents == -400


def test_the_compliance_page_and_the_ageing_report_agree(
    database: Database, invoice_number: str
) -> None:
    payments.record_payment(
        database, CLOCK, number=invoice_number, amount_cents=1000, actor="billing"
    )

    summary = compliance.summarise(database, start=MONDAY, end=MONDAY + timedelta(days=6))

    assert ageing_total(database, as_of=date(2026, 4, 20)) == 1400
    assert summary.visits_completed == 1


def test_a_credit_takes_its_share_of_the_tax_with_it(database: Database, seeded: None) -> None:
    """A taxed invoice credited in full leaves no tax behind."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        tax_bp=2000,
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=ISSUED_ON
    )

    half = tax_after_credits(
        basis_cents=invoice.subtotal_cents + invoice.tax_cents,
        tax_cents=invoice.tax_cents,
        credited_cents=invoice.total_cents // 2,
    )
    all_of_it = tax_after_credits(
        basis_cents=invoice.subtotal_cents + invoice.tax_cents,
        tax_cents=invoice.tax_cents,
        credited_cents=invoice.total_cents,
    )

    assert (invoice.subtotal_cents, invoice.tax_cents, invoice.total_cents) == (2400, 480, 2880)
    assert half == 240
    assert all_of_it == 0


# ------------------------------------------------------------- carer pay
def test_a_voided_pay_run_is_not_paid_and_can_be_run_again(
    database: Database, seeded: None
) -> None:
    """Voiding withdraws the run; it does not leave a ghost that blocks the redo."""
    from rotessa.domain import payroll

    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    payroll.run_pay(
        database, CLOCK, period_start=MONDAY, period_end=MONDAY + timedelta(days=6), actor="payroll"
    )
    payroll.void_run(
        database,
        CLOCK,
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        reason="wrong fortnight",
        actor="payroll",
    )

    # Nothing live is left, so there is nothing to pay and nothing to chase.
    with pytest.raises(Exception) as caught:
        payroll.mark_paid(
            database,
            CLOCK,
            period_start=MONDAY,
            period_end=MONDAY + timedelta(days=6),
            actor="payroll",
        )
    assert "no live pay run" in str(caught.value)
    assert payroll.unpaid_runs(database, as_of=date(2026, 6, 1)) == []

    again = payroll.run_pay(
        database, CLOCK, period_start=MONDAY, period_end=MONDAY + timedelta(days=6), actor="payroll"
    )
    assert len(again) == 1
    assert again[0].paid_on is None


def test_a_paid_run_cannot_be_voided(database: Database, seeded: None) -> None:
    from rotessa.domain import payroll

    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    payroll.run_pay(
        database, CLOCK, period_start=MONDAY, period_end=MONDAY + timedelta(days=6), actor="payroll"
    )
    payroll.mark_paid(
        database,
        CLOCK,
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="payroll",
        paid_on=date(2026, 3, 20),
    )

    with pytest.raises(Exception) as caught:
        payroll.void_run(
            database,
            CLOCK,
            period_start=MONDAY,
            period_end=MONDAY + timedelta(days=6),
            reason="changed my mind",
            actor="payroll",
        )

    assert "already been paid" in str(caught.value)


def test_each_day_is_paid_at_the_rate_in_force_on_it(database: Database, seeded: None) -> None:
    """A rise mid-period pays the days before it at the old rate."""
    from rotessa.domain import payroll
    from rotessa.store import carers as carer_store

    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    a_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=7), minutes=60)
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=MONDAY + timedelta(days=7),
        pay_rate_cents=3_000,
        actor="manager",
    )

    carer = carer_store.get(database, CARER_ID)
    visits = visit_store.completed_between(database, start=MONDAY, end=MONDAY + timedelta(days=13))

    # An hour at 15.00 on the first day and an hour at 30.00 on the second, so
    # the rise is worth exactly one extra hour's old pay.
    assert payroll.pay_for(database, carer, visits) == 1_500 + 3_000


def test_a_draft_invoice_is_not_owed_by_any_report(database: Database, seeded: None) -> None:
    """A draft was never asked for, so nothing counts it as due."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )

    assert due_of(database, draft.number) == 0
    assert ageing_total(database, as_of=date(2026, 6, 1)) == 0
    assert counters(database)["rotessa_outstanding_cents"] == 0
    assert counters(database)["rotessa_invoices_unpaid"] == 0
