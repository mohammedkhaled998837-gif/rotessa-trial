"""Payments that cannot be matched to a remittance."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_no_reference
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


def a_payment(
    database: Database, *, payment_id: str, invoice_id: str, reference: str | None
) -> None:
    """One payment on an invoice, with a reference or without one."""
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id=invoice_id,
            amount_cents=12_000,
            received_on=date(2026, 1, 12),
            method=PaymentMethod.BANK_TRANSFER,
            reference=reference,
            actor="office",
            created_at=CLOCK.now(),
        ),
    )


def an_invoice(database: Database) -> str:
    """One issued invoice on the seeded contract."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 2),
            due_on=date(2026, 1, 30),
            minutes_billed=600,
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )
    return "inv_1"


def test_a_payment_with_no_reference_is_listed(database: Database, seeded: None) -> None:
    a_payment(database, payment_id="pay_one", invoice_id=an_invoice(database), reference=None)

    report = payment_no_reference.payment_no_reference(database, **WINDOW)

    assert [row.payment_id for row in report.rows] == ["pay_one"]
    assert report.amount_cents == 12_000
    assert report.funders == 1


def test_a_payment_with_a_reference_is_left_out(database: Database, seeded: None) -> None:
    a_payment(database, payment_id="pay_two", invoice_id=an_invoice(database), reference="RM-44")

    assert payment_no_reference.payment_no_reference(database, **WINDOW).rows == ()


def test_a_blank_reference_counts_as_no_reference(database: Database, seeded: None) -> None:
    a_payment(database, payment_id="pay_three", invoice_id=an_invoice(database), reference="   ")

    assert [
        row.payment_id for row in payment_no_reference.payment_no_reference(database, **WINDOW).rows
    ] == ["pay_three"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        payment_no_reference.payment_no_reference(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "payment-no-reference", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "payment-no-reference",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "payment_id,invoice_reference,funder_reference,received_on,amount,method"
    )
