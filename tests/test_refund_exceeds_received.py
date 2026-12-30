"""Invoices that gave back more than they took in."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_exceeds_received
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database) -> None:
    """One part-paid invoice."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-700",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=InvoiceState.PART_PAID,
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


def a_payment(database: Database) -> None:
    """What the funder actually paid."""
    payment_store.record_payment(
        database,
        Payment(
            id="pay_1",
            invoice_id="inv_1",
            amount_cents=5_000,
            received_on=date(2026, 1, 20),
            method=PaymentMethod.BANK_TRANSFER,
            reference="RM-20",
            actor="office",
            created_at=CLOCK.now(),
        ),
    )


def a_refund(database: Database, *, refund_id: str, amount_cents: int) -> None:
    """One refund sent back on the invoice."""
    refund_store.insert(
        database,
        Refund(
            id=refund_id,
            invoice_id="inv_1",
            amount_cents=amount_cents,
            reason="overpaid",
            refunded_on=date(2026, 1, 25),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_refund_beyond_the_payment_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_payment(database)
    a_refund(database, refund_id="ref_1", amount_cents=7_000)

    report = refund_exceeds_received.refund_exceeds_received(database, **WINDOW)

    assert [row.invoice_reference for row in report.rows] == ["INV-700"]
    assert report.rows[0].over_cents == 2_000
    assert report.over_cents == 2_000


def test_a_refund_inside_the_payment_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_payment(database)
    a_refund(database, refund_id="ref_2", amount_cents=3_000)

    assert refund_exceeds_received.refund_exceeds_received(database, **WINDOW).rows == ()


def test_a_refund_with_no_payment_at_all_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_refund(database, refund_id="ref_3", amount_cents=1_000)

    report = refund_exceeds_received.refund_exceeds_received(database, **WINDOW)

    assert report.rows[0].over_cents == 1_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refund_exceeds_received.refund_exceeds_received(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "refund-exceeds-received", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "refund-exceeds-received",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_reference,funder_reference,received,refunded,over,last_refund_on"
    )
