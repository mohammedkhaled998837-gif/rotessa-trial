"""Refunds that went back before the invoice was paid."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_before_payment
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str) -> None:
    """One issued invoice on the seeded funder."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 3, 16),
            minutes_billed=600,
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_payment(database: Database, *, payment_id: str, invoice_id: str, received_on: date) -> None:
    """One receipt against an invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id=invoice_id,
            amount_cents=12_000,
            received_on=received_on,
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="desk",
            created_at=CLOCK.now(),
        ),
    )


def a_refund(database: Database, *, refund_id: str, invoice_id: str, refunded_on: date) -> None:
    """One refund against an invoice."""
    refund_store.insert(
        database,
        Refund(
            id=refund_id,
            invoice_id=invoice_id,
            amount_cents=2_500,
            reason="overpaid visit",
            refunded_on=refunded_on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_refund_before_the_first_payment_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-R1")
    a_payment(database, payment_id="pay_a", invoice_id="inv_a", received_on=date(2026, 3, 12))
    a_refund(database, refund_id="ref_a", invoice_id="inv_a", refunded_on=date(2026, 3, 6))

    report = refund_before_payment.refund_before_payment(database, **WINDOW)

    assert [row.refund_id for row in report.rows] == ["ref_a"]
    assert report.rows[0].days_early == 6
    assert report.amount_cents == 2_500


def test_a_refund_after_the_first_payment_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-R2")
    a_payment(database, payment_id="pay_b", invoice_id="inv_b", received_on=date(2026, 3, 4))
    a_refund(database, refund_id="ref_b", invoice_id="inv_b", refunded_on=date(2026, 3, 10))

    assert refund_before_payment.refund_before_payment(database, **WINDOW).rows == ()


def test_a_refund_on_an_invoice_never_paid_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-R3")
    a_refund(database, refund_id="ref_c", invoice_id="inv_c", refunded_on=date(2026, 3, 10))

    assert refund_before_payment.refund_before_payment(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "refund-before-payment", "--from", "2026-03-01", "--to", "2026-03-31"
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "refund-before-payment",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "refund_id,number,funder_reference,amount_cents,refunded_on,first_paid_on"
    )
