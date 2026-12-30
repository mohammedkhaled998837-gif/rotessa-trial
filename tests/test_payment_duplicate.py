"""Invoices that took the same money twice on one day."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_duplicate
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database) -> None:
    """One issued invoice for the funder to pay."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-200",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 15),
            due_on=date(2026, 2, 14),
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


def a_payment(database: Database, *, payment_id: str, amount_cents: int, received_on: date) -> None:
    """One payment against the invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id="inv_1",
            amount_cents=amount_cents,
            received_on=received_on,
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="office",
            created_at=CLOCK.now(),
        ),
    )


def test_the_same_amount_twice_in_a_day_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_payment(database, payment_id="pay_1", amount_cents=12_000, received_on=date(2026, 1, 20))
    a_payment(database, payment_id="pay_2", amount_cents=12_000, received_on=date(2026, 1, 20))

    report = payment_duplicate.payment_duplicate(database, **WINDOW)

    assert report.groups == 1
    assert report.rows[0].invoice_reference == "INV-200"
    assert report.rows[0].payments == 2
    assert report.amount_cents == 12_000


def test_two_amounts_on_one_day_are_not_a_duplicate(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_payment(database, payment_id="pay_3", amount_cents=12_000, received_on=date(2026, 1, 20))
    a_payment(database, payment_id="pay_4", amount_cents=6_000, received_on=date(2026, 1, 20))

    assert payment_duplicate.payment_duplicate(database, **WINDOW).rows == ()


def test_the_same_amount_on_two_days_is_not_a_duplicate(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_payment(database, payment_id="pay_5", amount_cents=6_000, received_on=date(2026, 1, 20))
    a_payment(database, payment_id="pay_6", amount_cents=6_000, received_on=date(2026, 1, 21))

    assert payment_duplicate.payment_duplicate(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        payment_duplicate.payment_duplicate(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "payment-duplicate", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "payment-duplicate",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("invoice_reference,funder_reference,received_on,amount,payments")
