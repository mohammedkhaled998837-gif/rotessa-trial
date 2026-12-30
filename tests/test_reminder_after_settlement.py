"""Reminders sent on an invoice already paid."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reminder_after_settlement
from rotessa.specs.enums import InvoiceState, PaymentMethod, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceReminder, Payment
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


def a_reminder(database: Database, *, reminder_id: str, invoice_id: str) -> None:
    """One reminder sent on the twentieth."""
    reminder_store.insert(
        database,
        InvoiceReminder(
            id=reminder_id,
            invoice_id=invoice_id,
            sent_on=date(2026, 3, 20),
            channel=ReminderChannel.EMAIL,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_reminder_on_a_settled_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-M1", total_cents=10_000)
    a_payment(database, payment_id="pay_a", invoice_id="inv_a", amount_cents=10_000)
    a_reminder(database, reminder_id="rem_a", invoice_id="inv_a")

    report = reminder_after_settlement.reminder_after_settlement(database, **WINDOW)

    assert [row.reminder_id for row in report.rows] == ["rem_a"]
    assert report.amount_cents == 10_000


def test_a_reminder_on_an_unpaid_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-M2", total_cents=10_000)
    a_payment(database, payment_id="pay_b", invoice_id="inv_b", amount_cents=4_000)
    a_reminder(database, reminder_id="rem_b", invoice_id="inv_b")

    assert reminder_after_settlement.reminder_after_settlement(database, **WINDOW).rows == ()


def test_a_reminder_on_an_invoice_never_paid_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-M3", total_cents=10_000)
    a_reminder(database, reminder_id="rem_c", invoice_id="inv_c")

    assert reminder_after_settlement.reminder_after_settlement(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "reminder-after-settlement",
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
        "reminder-after-settlement",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reminder_id,number,funder_reference,sent_on,total_cents,received_cents"
    )
