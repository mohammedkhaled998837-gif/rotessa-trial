"""A refund belongs on the funder's statement.

Money sent back to a funder puts the debt on their account again. A statement that lists invoices,
credits and payments and not refunds says the funder owes less than they do, which is the one
number a finance team reads the statement for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from rotessa.clock import FrozenClock
from rotessa.domain import statement
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment, Refund
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, invoice_id: str, number: str, total: int) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 31),
            due_on=date(2026, 4, 30),
            minutes_billed=600,
            subtotal_cents=total,
            tax_cents=0,
            total_cents=total,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_payment(database: Database, *, payment_id: str, invoice_id: str, amount: int) -> None:
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id=invoice_id,
            amount_cents=amount,
            method=PaymentMethod.BANK_TRANSFER,
            reference="BACS-1",
            received_on=date(2026, 4, 2),
            actor="desk",
            created_at=CLOCK.now(),
        ),
    )


def a_refund(database: Database, *, refund_id: str, invoice_id: str, amount: int) -> None:
    refund_store.insert(
        database,
        Refund(
            id=refund_id,
            invoice_id=invoice_id,
            amount_cents=amount,
            reason="overpaid",
            refunded_on=date(2026, 4, 10),
            created_at=CLOCK.now(),
            created_by="trial",
        ),
    )


def test_a_refund_puts_the_debt_back_on_the_statement(database, seeded):
    an_invoice(database, invoice_id="inv_1", number="INV-1", total=5_000)
    a_payment(database, payment_id="pay_1", invoice_id="inv_1", amount=5_000)
    a_refund(database, refund_id="ref_1", invoice_id="inv_1", amount=500)
    account = statement.for_funder(
        database, funder_reference="FUN-001", start=date(2026, 4, 1), end=date(2026, 4, 30)
    )
    assert account.refunded_cents == 500
    assert account.closing_cents == 500


def test_the_statement_lists_the_refund_as_its_own_line(database, seeded):
    an_invoice(database, invoice_id="inv_1", number="INV-1", total=5_000)
    a_payment(database, payment_id="pay_1", invoice_id="inv_1", amount=5_000)
    a_refund(database, refund_id="ref_1", invoice_id="inv_1", amount=500)
    account = statement.for_funder(
        database, funder_reference="FUN-001", start=date(2026, 4, 1), end=date(2026, 4, 30)
    )
    kinds = [line.kind for line in account.lines]
    assert kinds == [statement.KIND_PAYMENT, statement.KIND_REFUND]


def test_a_refund_is_not_a_payment_on_the_statement(database, seeded):
    an_invoice(database, invoice_id="inv_1", number="INV-1", total=5_000)
    a_payment(database, payment_id="pay_1", invoice_id="inv_1", amount=5_000)
    a_refund(database, refund_id="ref_1", invoice_id="inv_1", amount=500)
    account = statement.for_funder(
        database, funder_reference="FUN-001", start=date(2026, 4, 1), end=date(2026, 4, 30)
    )
    assert account.paid_cents == 5_000
    assert account.refunded_cents == 500
