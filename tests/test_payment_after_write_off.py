"""Payments received after the balance was written off."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_after_write_off
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment, WriteOff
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


def a_write_off(database: Database, *, write_off_id: str, invoice_id: str) -> None:
    """One balance given up on, on the sixth."""
    write_off_store.insert(
        database,
        WriteOff(
            id=write_off_id,
            invoice_id=invoice_id,
            amount_cents=12_000,
            reason="funder went quiet",
            written_off_on=date(2026, 3, 6),
            created_at=CLOCK.now(),
            created_by="desk",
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


def test_a_payment_after_the_write_off_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-A9")
    a_write_off(database, write_off_id="wo_a", invoice_id="inv_a")
    a_payment(database, payment_id="pay_a", invoice_id="inv_a", received_on=date(2026, 3, 12))

    report = payment_after_write_off.payment_after_write_off(database, **WINDOW)

    assert [row.payment_id for row in report.rows] == ["pay_a"]
    assert report.rows[0].days_late == 6
    assert report.amount_cents == 12_000


def test_a_payment_before_the_write_off_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-A8")
    a_write_off(database, write_off_id="wo_b", invoice_id="inv_b")
    a_payment(database, payment_id="pay_b", invoice_id="inv_b", received_on=date(2026, 3, 4))

    assert payment_after_write_off.payment_after_write_off(database, **WINDOW).rows == ()


def test_a_payment_on_an_invoice_never_written_off_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-A7")
    a_payment(database, payment_id="pay_c", invoice_id="inv_c", received_on=date(2026, 3, 12))

    assert payment_after_write_off.payment_after_write_off(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "payment-after-write-off",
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
        "payment-after-write-off",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "payment_id,number,funder_reference,amount_cents,received_on,written_off_on,days_late"
    )
