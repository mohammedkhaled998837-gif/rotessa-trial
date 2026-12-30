"""
What each client was billed, month by month. The months are the months the invoices were
issued in, and a client with no billing in a month has no row for it rather than a zero.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_billing_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def an_invoice(
    database: Database,
    *,
    number: str,
    issued_on: date,
    amount_cents: int,
    state: InvoiceState = InvoiceState.ISSUED,
) -> None:
    """One invoice with a line for the seeded client."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=issued_on.replace(day=1),
            period_end=issued_on,
            state=state,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id=f"line_{number}",
            invoice_id=f"inv_{number}",
            position=1,
            client_reference="CLI-0001",
            description="personal care",
            visits=1,
            minutes=600,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_each_month_is_read_apart(database: Database, seeded: None) -> None:
    an_invoice(database, number="1", issued_on=date(2026, 1, 31), amount_cents=20_000)
    an_invoice(database, number="2", issued_on=date(2026, 3, 31), amount_cents=30_000)

    report = client_billing_trend.client_billing_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert report.billed_cents == 50_000
    assert report.clients == 1


def test_a_void_invoice_billed_nothing(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        number="1",
        issued_on=date(2026, 2, 28),
        amount_cents=20_000,
        state=InvoiceState.VOID,
    )

    rows = client_billing_trend.client_billing_trend(database, **WINDOW).rows
    assert [(r.month_start, r.billed_cents) for r in rows] == [(date(2026, 2, 1), 20_000)]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_billing_trend.client_billing_trend(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-billing-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-billing-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,month,minutes,billed_cents"
