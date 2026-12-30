"""Payments received before the period they settle began."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_before_period_start
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, period_start: date) -> None:
    """One issued invoice billing whatever period it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=period_start,
            period_end=date(2026, 3, 14),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 3, 29),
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


def test_a_payment_before_the_period_began_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-G1", period_start=date(2026, 3, 10))
    a_payment(database, payment_id="pay_a", invoice_id="inv_a", received_on=date(2026, 3, 4))

    report = payment_before_period_start.payment_before_period_start(database, **WINDOW)

    assert [row.payment_id for row in report.rows] == ["pay_a"]
    assert report.rows[0].days_early == 6
    assert report.amount_cents == 12_000


def test_a_payment_after_the_period_began_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-G2", period_start=date(2026, 3, 2))
    a_payment(database, payment_id="pay_b", invoice_id="inv_b", received_on=date(2026, 3, 20))

    assert payment_before_period_start.payment_before_period_start(database, **WINDOW).rows == ()


def test_a_payment_on_the_first_period_day_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-G3", period_start=date(2026, 3, 6))
    a_payment(database, payment_id="pay_c", invoice_id="inv_c", received_on=date(2026, 3, 6))

    assert payment_before_period_start.payment_before_period_start(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "payment-before-period-start",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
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
        "payment-before-period-start",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "payment_id,number,funder_reference,amount_cents,received_on,period_start"
    )
