"""What each client was billed an hour, month by month.

The hour is the invoice lines' own money over their own minutes, so it is what was billed.
what was agreed.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_rate_trend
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
    database: Database, *, number: str, issued_on: date, minutes: int, amount_cents: int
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
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=minutes,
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
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_each_month_carries_its_own_hour(database: Database, seeded: None) -> None:
    an_invoice(database, number="1", issued_on=date(2026, 1, 31), minutes=600, amount_cents=24_000)
    an_invoice(database, number="2", issued_on=date(2026, 3, 31), minutes=600, amount_cents=18_000)

    report = client_rate_trend.client_rate_trend(database, **WINDOW)

    assert [row.rate_cents for row in report.rows] == [2_400, 1_800]
    assert report.clients == 1


def test_a_window_with_no_billing_has_no_rows(database: Database, seeded: None) -> None:
    assert client_rate_trend.client_rate_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_rate_trend.client_rate_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-rate-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-rate-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("client_reference,month,minutes,billed_cents,rate_cents")
