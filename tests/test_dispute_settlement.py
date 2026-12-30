"""How long funders held money in queries, and what each month released.

A dispute is read against the month it was resolved in; the wait runs from the day it opened.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_settlement
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_invoice(database: Database) -> str:
    """One issued invoice to hang a query on."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_query",
            number="INV-9500",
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
    return "inv_query"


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


def test_a_cleared_query_is_read_in_the_month_it_cleared(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="a",
        amount=6_000,
        opened_on=date(2025, 12, 20),
        resolved_on=date(2026, 1, 9),
    )
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="b",
        amount=2_000,
        opened_on=date(2026, 1, 1),
        resolved_on=date(2026, 1, 11),
    )

    report = dispute_settlement.dispute_settlement(database, **WINDOW)

    january = report.months[0]
    assert january.settled == 2
    assert january.amount_cents == 8_000
    assert january.average_wait == 15.0
    assert january.longest_wait == 20


def test_a_query_still_open_has_no_wait(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_dispute(
        database,
        invoice_id=invoice_id,
        suffix="c",
        amount=1_000,
        opened_on=date(2026, 1, 4),
    )

    report = dispute_settlement.dispute_settlement(database, **WINDOW)

    assert report.months[0].average_wait is None
    assert report.amount_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        dispute_settlement.dispute_settlement(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "dispute-settlement", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "dispute-settlement",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,settled,amount_cents,average_wait_days,longest_wait_days")
