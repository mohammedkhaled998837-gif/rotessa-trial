"""Payments received against a draft invoice."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payment_on_draft_invoice
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, state: InvoiceState) -> None:
    """One invoice in whatever state it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=state,
            issued_on=None if state is InvoiceState.DRAFT else date(2026, 3, 2),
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


def a_payment(database: Database, *, payment_id: str, invoice_id: str) -> None:
    """One receipt against an invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id=payment_id,
            invoice_id=invoice_id,
            amount_cents=12_000,
            received_on=date(2026, 3, 10),
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="desk",
            created_at=CLOCK.now(),
        ),
    )


def test_a_payment_on_a_draft_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-P1", state=InvoiceState.DRAFT)
    a_payment(database, payment_id="pay_a", invoice_id="inv_a")

    report = payment_on_draft_invoice.payment_on_draft_invoice(database, **WINDOW)

    assert [row.payment_id for row in report.rows] == ["pay_a"]
    assert report.amount_cents == 12_000


def test_a_payment_on_an_issued_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-P2", state=InvoiceState.ISSUED)
    a_payment(database, payment_id="pay_b", invoice_id="inv_b")

    assert payment_on_draft_invoice.payment_on_draft_invoice(database, **WINDOW).rows == ()


def test_a_payment_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-P3", state=InvoiceState.DRAFT)

    assert (
        payment_on_draft_invoice.payment_on_draft_invoice(
            database, start=date(2026, 4, 1), end=date(2026, 4, 30)
        ).rows
        == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "payment-on-draft-invoice",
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
        "payment-on-draft-invoice",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("payment_id,number,funder_reference,amount_cents,received_on")
