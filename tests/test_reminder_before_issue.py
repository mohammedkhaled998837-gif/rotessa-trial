"""Reminders sent before the invoice they chase was issued."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reminder_before_issue
from rotessa.specs.enums import InvoiceState, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceReminder
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, issued_on: date) -> None:
    """One issued invoice with whatever issue day it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=date(2026, 4, 14),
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


def a_reminder(database: Database, *, reminder_id: str, invoice_id: str, sent_on: date) -> None:
    """One reminder on whatever day it was sent."""
    reminder_store.insert(
        database,
        InvoiceReminder(
            id=reminder_id,
            invoice_id=invoice_id,
            sent_on=sent_on,
            channel=ReminderChannel.EMAIL,
            note="",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_reminder_sent_before_the_invoice_was_issued_is_listed(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-N1", issued_on=date(2026, 3, 12))
    a_reminder(database, reminder_id="rem_a", invoice_id="inv_a", sent_on=date(2026, 3, 5))

    report = reminder_before_issue.reminder_before_issue(database, **WINDOW)

    assert [row.reminder_id for row in report.rows] == ["rem_a"]
    assert report.rows[0].days_early == 7


def test_a_reminder_sent_after_the_invoice_was_issued_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-N2", issued_on=date(2026, 3, 5))
    a_reminder(database, reminder_id="rem_b", invoice_id="inv_b", sent_on=date(2026, 3, 12))

    assert reminder_before_issue.reminder_before_issue(database, **WINDOW).rows == ()


def test_a_reminder_sent_on_the_issue_day_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-N3", issued_on=date(2026, 3, 8))
    a_reminder(database, reminder_id="rem_c", invoice_id="inv_c", sent_on=date(2026, 3, 8))

    assert reminder_before_issue.reminder_before_issue(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "reminder-before-issue", "--from", "2026-03-01", "--to", "2026-03-31"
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
        "reminder-before-issue",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reminder_id,number,funder_reference,sent_on,issued_on,days_early"
    )
