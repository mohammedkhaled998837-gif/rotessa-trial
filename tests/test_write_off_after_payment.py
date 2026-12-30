"""Write-offs booked on an invoice already paid in full."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import write_off_after_payment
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


def an_invoice(database: Database, *, invoice_id: str, number: str, total_cents: int) -> None:
    """One issued invoice asking for whatever total it is given."""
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
            subtotal_cents=total_cents,
            tax_cents=0,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_payment(database: Database, *, payment_id: str, invoice_id: str, amount_cents: int) -> None:
    """One receipt against an invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id=invoice_id,
            amount_cents=amount_cents,
            received_on=date(2026, 3, 8),
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="desk",
            created_at=CLOCK.now(),
        ),
    )


def a_write_off(database: Database, *, write_off_id: str, invoice_id: str) -> None:
    """One balance given up on."""
    write_off_store.insert(
        database,
        WriteOff(
            id=write_off_id,
            invoice_id=invoice_id,
            amount_cents=1_500,
            reason="funder went quiet",
            written_off_on=date(2026, 3, 12),
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_write_off_on_a_paid_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-U1", total_cents=10_000)
    a_payment(database, payment_id="pay_a", invoice_id="inv_a", amount_cents=10_000)
    a_write_off(database, write_off_id="wo_a", invoice_id="inv_a")

    report = write_off_after_payment.write_off_after_payment(database, **WINDOW)

    assert [row.write_off_id for row in report.rows] == ["wo_a"]
    assert report.amount_cents == 1_500


def test_a_write_off_on_a_part_paid_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-U2", total_cents=10_000)
    a_payment(database, payment_id="pay_b", invoice_id="inv_b", amount_cents=4_000)
    a_write_off(database, write_off_id="wo_b", invoice_id="inv_b")

    assert write_off_after_payment.write_off_after_payment(database, **WINDOW).rows == ()


def test_a_write_off_on_an_unpaid_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-U3", total_cents=10_000)
    a_write_off(database, write_off_id="wo_c", invoice_id="inv_c")

    assert write_off_after_payment.write_off_after_payment(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "write-off-after-payment",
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
        "write-off-after-payment",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "write_off_id,number,funder_reference,amount_cents,written_off_on,total_cents,"
        "received_cents"
    )
