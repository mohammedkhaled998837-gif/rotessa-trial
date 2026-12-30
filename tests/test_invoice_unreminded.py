"""Invoices that fell due and were never chased.

An invoice counts when it fell due inside the window, still owes money on the last day of the
window, and has no reminder recorded against it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_unreminded
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceReminder
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, invoice_id: str, due_on: date) -> None:
    """One issued invoice for the seeded funder."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=f"INV-{invoice_id}",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 7),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 2),
            due_on=due_on,
            minutes_billed=60,
            subtotal_cents=3000,
            tax_cents=0,
            total_cents=3000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        billing_store.line_to_record(
            {
                "id": f"line_{invoice_id}",
                "invoice_id": invoice_id,
                "position": 1,
                "client_reference": "CL-1",
                "description": "personal care",
                "visits": 1,
                "minutes": 60,
                "rate_cents": 3000,
                "amount_cents": 3000,
                "funded": True,
            }
        ),
    )


def a_reminder(database: Database, *, invoice_id: str, sent_on: date) -> None:
    """One reminder sent about an invoice."""
    reminder_store.insert(
        database,
        InvoiceReminder(
            id=f"rem_{invoice_id}",
            invoice_id=invoice_id,
            sent_on=sent_on,
            channel=ReminderChannel.EMAIL,
            note="chased",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_an_unchased_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_one", due_on=date(2026, 1, 10))

    report = invoice_unreminded.invoice_unreminded(database, **WINDOW)

    assert report.invoices == 1
    assert report.rows[0].number == "INV-inv_one"
    assert report.rows[0].days_late == 21
    assert report.due_cents == 3000


def test_a_chased_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_two", due_on=date(2026, 1, 12))
    a_reminder(database, invoice_id="inv_two", sent_on=date(2026, 1, 20))

    assert invoice_unreminded.invoice_unreminded(database, **WINDOW).rows == ()


def test_an_invoice_due_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_three", due_on=date(2026, 3, 5))

    assert invoice_unreminded.invoice_unreminded(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_unreminded.invoice_unreminded(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "invoice-unreminded", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "invoice-unreminded",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "number,funder_reference,due_on,days_late,due_cents"
