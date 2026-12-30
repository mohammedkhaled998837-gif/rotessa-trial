"""What the funders' agreed schedules put down for each month.

An instalment is read against the month it falls due in; the invoices figure is schedules touched.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import instalment_due
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database
from rotessa.store.records import Instalment, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_invoice(database: Database, *, suffix: str) -> str:
    """One issued invoice with a schedule."""
    now = CLOCK.now()
    invoice_id = f"inv_sched_{suffix}"
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=f"INV-93{suffix}",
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
    return invoice_id


def a_part(
    database: Database, *, invoice_id: str, sequence: int, due_on: date, amount: int
) -> None:
    """One part of a schedule."""
    instalment_store.insert(
        database,
        Instalment(
            id=f"inst_{invoice_id}_{sequence}",
            invoice_id=invoice_id,
            sequence=sequence,
            amount_cents=amount,
            due_on=due_on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_the_month_carries_what_its_schedules_put_down(database: Database, seeded: None) -> None:
    first = an_invoice(database, suffix="1")
    second = an_invoice(database, suffix="2")
    a_part(database, invoice_id=first, sequence=1, due_on=date(2026, 1, 15), amount=8_000)
    a_part(database, invoice_id=first, sequence=2, due_on=date(2026, 1, 29), amount=8_000)
    a_part(database, invoice_id=second, sequence=1, due_on=date(2026, 2, 15), amount=12_000)

    report = instalment_due.instalment_due(database, **WINDOW)

    january = report.months[0]
    assert (january.instalments, january.invoices, january.amount_cents) == (2, 1, 16_000)
    assert january.average_cents == 8_000
    assert report.months[1].invoices == 1
    assert report.amount_cents == 28_000


def test_a_month_with_no_schedule_has_no_average(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database, suffix="3")
    a_part(database, invoice_id=invoice_id, sequence=1, due_on=date(2026, 1, 9), amount=5_000)

    report = instalment_due.instalment_due(database, **WINDOW)

    assert report.months[1].average_cents is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        instalment_due.instalment_due(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "instalment-due", "--from", "2026-01-01", "--to", "2026-02-28")

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "instalment-due", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,instalments,invoices,amount_cents,average_cents"
