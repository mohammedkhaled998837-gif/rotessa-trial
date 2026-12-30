"""How hard the agency chased its unpaid invoices each month.

A reminder is read against the month it was sent in, and the invoice count is the distinct invoices
chased.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import reminder_pace
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceReminder
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def two_invoices(database: Database) -> None:
    """Two issued invoices to chase."""
    now = CLOCK.now()
    for index in (1, 2):
        billing_store.insert_invoice(
            database,
            Invoice(
                id=f"inv_chase_{index}",
                number=f"INV-92{index:02d}",
                funder_id=FUNDER_ID,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 31),
                state=InvoiceState.ISSUED,
                issued_on=date(2026, 1, 31),
                due_on=date(2026, 2, 28),
                minutes_billed=600,
                subtotal_cents=24_000,
                tax_cents=0,
                total_cents=24_000,
                credited_cents=0,
                retained_cents=0,
                created_at=now,
                updated_at=now,
            ),
        )


def a_reminder(
    database: Database,
    *,
    invoice_id: str,
    suffix: str,
    sent_on: date,
    channel: ReminderChannel = ReminderChannel.EMAIL,
) -> None:
    """One reminder about one invoice."""
    reminder_store.insert(
        database,
        InvoiceReminder(
            id=f"rem_{suffix}",
            invoice_id=invoice_id,
            sent_on=sent_on,
            channel=channel,
            note="chased",
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_the_pace_is_reminders_over_the_invoices_chased(database: Database, seeded: None) -> None:
    two_invoices(database)
    a_reminder(database, invoice_id="inv_chase_1", suffix="a", sent_on=date(2026, 1, 5))
    a_reminder(database, invoice_id="inv_chase_1", suffix="b", sent_on=date(2026, 1, 12))
    a_reminder(
        database,
        invoice_id="inv_chase_2",
        suffix="c",
        sent_on=date(2026, 1, 12),
        channel=ReminderChannel.PHONE,
    )

    report = reminder_pace.reminder_pace(database, **WINDOW)

    january = report.months[0]
    assert january.reminders == 3
    assert january.invoices == 2
    assert january.per_invoice == 1.5
    assert january.busiest == "email"


def test_a_month_with_nothing_chased_has_no_pace(database: Database, seeded: None) -> None:
    two_invoices(database)
    a_reminder(database, invoice_id="inv_chase_1", suffix="d", sent_on=date(2026, 1, 9))

    report = reminder_pace.reminder_pace(database, **WINDOW)

    assert report.months[1].per_invoice is None
    assert report.months[1].busiest is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        reminder_pace.reminder_pace(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "reminder-pace", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "reminder-pace", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,channel,reminders,invoices,per_invoice"
