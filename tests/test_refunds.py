"""Refunds: money the agency is holding, sent back, and what that does to a balance.

The dangerous case is a refund that looks like a payment: money the agency never
received, sent back against an invoice that still owes. These tests pin the
figure it may not exceed, the states it may not touch, and the fact that sending
money back puts the debt back on the invoice.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, payments, refunds
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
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
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def pay_in_full(database: Database, number: str) -> None:
    """The invoice settled, so the agency is holding the money."""
    payments.record_payment(
        database,
        CLOCK,
        number=number,
        amount_cents=2400,
        received_on=date(2026, 3, 20),
        method=PaymentMethod.BANK_TRANSFER,
        actor="billing",
    )


def test_nothing_is_refundable_before_the_money_arrives(database: Database, issued: str) -> None:
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None

    assert refund_store.refundable(database, invoice.id) == 0


def test_the_money_held_is_what_may_be_sent_back(database: Database, issued: str) -> None:
    pay_in_full(database, issued)
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None

    assert refund_store.refundable(database, invoice.id) == 2400


def test_a_refund_reduces_what_may_still_be_sent_back(database: Database, issued: str) -> None:
    pay_in_full(database, issued)
    refunds.refund(database, CLOCK, number=issued, amount_cents=600, reason="returned", actor="sam")
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None

    assert refund_store.refundable(database, invoice.id) == 1800


def test_a_refund_larger_than_the_money_held_is_refused(database: Database, issued: str) -> None:
    pay_in_full(database, issued)

    with pytest.raises(RuleError) as caught:
        refunds.refund(
            database, CLOCK, number=issued, amount_cents=2401, reason="too much", actor="sam"
        )

    assert "larger than the money held" in str(caught.value)


def test_an_invoice_that_owes_money_holds_nothing_to_refund(
    database: Database, issued: str
) -> None:
    with pytest.raises(RuleError) as caught:
        refunds.refund(
            database, CLOCK, number=issued, amount_cents=100, reason="wrong", actor="sam"
        )

    assert "no money is being held" in str(caught.value)


@pytest.mark.parametrize("amount", [0, -50])
def test_a_refund_has_to_be_a_positive_amount(database: Database, issued: str, amount: int) -> None:
    pay_in_full(database, issued)

    with pytest.raises(InputError):
        refunds.refund(database, CLOCK, number=issued, amount_cents=amount, reason="x", actor="sam")


def test_a_refund_needs_a_reason(database: Database, issued: str) -> None:
    pay_in_full(database, issued)

    with pytest.raises(InputError) as caught:
        refunds.refund(database, CLOCK, number=issued, amount_cents=100, reason=" ", actor="sam")

    assert "needs a reason" in str(caught.value)


def test_a_draft_cannot_be_refunded(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    draft = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )

    with pytest.raises(RuleError):
        refunds.refund(
            database, CLOCK, number=draft.number, amount_cents=100, reason="x", actor="sam"
        )


def test_a_refund_puts_the_money_back_on_the_invoice(database: Database, issued: str) -> None:
    pay_in_full(database, issued)
    invoice = billing_store.find_invoice(database, issued)
    assert invoice is not None
    assert billing_store.outstanding(database, invoice.id) == 0

    refunds.refund(database, CLOCK, number=issued, amount_cents=400, reason="returned", actor="sam")

    assert billing_store.outstanding(database, invoice.id) == 400
    moved = billing_store.find_invoice(database, issued)
    assert moved is not None
    assert moved.state is InvoiceState.PART_PAID


def test_the_period_report_names_the_funder_and_the_reason(database: Database, issued: str) -> None:
    pay_in_full(database, issued)
    refunds.refund(
        database,
        CLOCK,
        number=issued,
        amount_cents=600,
        reason="returned",
        actor="sam",
        refunded_on=date(2026, 4, 2),
    )

    rows = refunds.refunds_in_period(database, start=date(2026, 4, 1), end=date(2026, 4, 30))

    assert [row.invoice_number for row in rows] == [issued]
    assert rows[0].funder_reference == "FUN-001"
    assert rows[0].amount_cents == 600
    assert rows[0].reason == "returned"


def test_a_backwards_window_is_refused(database: Database) -> None:
    with pytest.raises(InputError):
        refunds.refunds_in_period(database, start=date(2026, 5, 1), end=date(2026, 4, 1))


def test_the_command_refunds_and_lists_it(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-20")

    status, out, _ = run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "6.00",
        "--reason",
        "returned",
        "--on",
        "2026-03-25",
    )
    assert status == 0
    assert "returned" in out
    assert json_ok(capsys, "invoice", "refunds", number)[0]["amount_cents"] == 600
    period = json_ok(capsys, "report", "refunds", "--from", "2026-03-01", "--to", "2026-03-31")
    assert [row["invoice"] for row in period] == [number]


def test_the_refunds_can_be_added_up_by_reason(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-15")
    run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "5.00",
        "--reason",
        "overpaid",
        "--on",
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "refunds", "--from", "2026-03-01", "--to", "2026-03-31", "--by-reason"
    )

    assert len(rows) == 1
    assert rows[0]["reason"] == "overpaid"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] == 500


def test_the_refund_reasons_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-15")
    run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "5.00",
        "--reason",
        "overpaid",
        "--on",
        "2026-03-20",
    )

    status, out, _ = run(
        capsys,
        "report",
        "refunds",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-reason",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["reason", "lines", "amount"]
    assert rows[1] == ["overpaid", "1", "5.00"]


def test_the_refunds_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-15")
    run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "5.00",
        "--reason",
        "overpaid",
        "--on",
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "refunds", "--from", "2026-03-01", "--to", "2026-03-31", "--by-funder"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["lines"] == 1
    assert rows[0]["amount_cents"] == 500


def test_the_funder_totals_for_refunds_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-15")
    run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "5.00",
        "--reason",
        "overpaid",
        "--on",
        "2026-03-20",
    )

    status, out, _ = run(
        capsys,
        "report",
        "refunds",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-funder",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1] == ["FUN-001", "1", "5.00"]


# The credit notes of a period: the corrections, by reason and by month.


def a_credited_invoice(capsys: pytest.CaptureFixture[str], *, reason: str, amount: str) -> str:
    """The March invoice, issued and then corrected once."""
    number = an_issued_invoice(capsys)
    run(
        capsys,
        "invoice",
        "credit",
        number,
        "--amount",
        amount,
        "--reason",
        reason,
        "--on",
        "2026-03-15",
    )
    return number


def test_the_credits_are_added_up_by_reason(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    rows = json_ok(capsys, "report", "credits", "--from", "2026-03-01", "--to", "2026-03-31")

    assert len(rows) == 1
    assert rows[0]["reason"] == "two visits cancelled"
    assert rows[0]["amount_cents"] == 400


def test_the_credits_are_added_up_by_month(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    rows = json_ok(
        capsys, "report", "credits", "--from", "2026-03-01", "--to", "2026-04-30", "--by-month"
    )

    assert [row["month"] for row in rows] == ["2026-03"]
    assert rows[0]["amount_cents"] == 400


def test_the_credits_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    status, out, _ = run(
        capsys, "report", "credits", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["reason", "lines", "amount"]
    assert rows[1] == ["two visits cancelled", "1", "4.00"]


def test_the_credit_months_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    status, out, _ = run(
        capsys,
        "report",
        "credits",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-month",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["month", "lines", "amount"]
    assert rows[1] == ["2026-03", "1", "4.00"]


def test_the_refunds_can_be_grouped_by_month(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-15")
    run(
        capsys,
        "invoice",
        "refund",
        number,
        "--amount",
        "5.00",
        "--reason",
        "overpaid",
        "--on",
        "2026-03-20",
    )

    rows = json_ok(
        capsys, "report", "refunds", "--from", "2026-03-01", "--to", "2026-04-30", "--by-month"
    )

    assert [row["month"] for row in rows] == ["2026-03"]
    assert rows[0]["amount_cents"] == 500


def test_the_credits_can_be_added_up_per_funder(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    rows = json_ok(
        capsys, "report", "credits", "--from", "2026-03-01", "--to", "2026-03-31", "--by-funder"
    )

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["amount_cents"] == 400


def test_the_funder_totals_for_credits_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    a_credited_invoice(capsys, reason="two visits cancelled", amount="4.00")

    status, out, _ = run(
        capsys,
        "report",
        "credits",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--by-funder",
        "--csv",
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "invoices", "amount"]
    assert rows[1] == ["FUN-001", "1", "4.00"]
