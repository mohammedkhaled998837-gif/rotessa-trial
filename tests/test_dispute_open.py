"""Which invoices are held in an open query.

A query is open when it has no resolution on or before the day the report is run.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_open
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database) -> str:
    """One issued invoice to hang a query on."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_held",
            number="INV-9600",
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
    return "inv_held"


def a_dispute(
    database: Database,
    *,
    invoice_id: str,
    suffix: str,
    amount: int,
    opened_on: date,
    resolved_on: date | None = None,
) -> None:
    """One query a funder raised."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=f"dsp_{suffix}",
            invoice_id=invoice_id,
            amount_cents=amount,
            reason="hours queried",
            opened_on=opened_on,
            resolved_on=resolved_on,
            outcome=None if resolved_on is None else "upheld",
            note=None,
            created_at=CLOCK.now(),
            created_by="funder",
        ),
    )


def test_an_open_query_is_named_with_its_invoice_and_wait(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="a",
        amount=7_000,
        opened_on=date(2026, 1, 10),
    )
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="b",
        amount=3_000,
        opened_on=date(2026, 1, 1),
        resolved_on=date(2026, 1, 20),
    )

    report = dispute_open.dispute_open(database, as_of=date(2026, 3, 1))

    assert report.queries == 1
    assert report.held_cents == 7_000
    assert report.rows[0].invoice_number == "INV-9600"
    assert report.rows[0].open_days == 50


def test_a_settled_query_is_not_counted(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="c",
        amount=1_000,
        opened_on=date(2026, 1, 5),
        resolved_on=date(2026, 1, 9),
    )

    report = dispute_open.dispute_open(database, as_of=date(2026, 3, 1))

    assert report.rows == ()
    assert report.oldest_days == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "dispute-open", "--as-of", "2026-03-01")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "dispute-open", "--as-of", "2026-03-01", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("invoice_number,reason,amount_cents,opened_on,open_days")
