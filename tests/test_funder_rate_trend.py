"""What each funder's hour was actually worth, month by month.

The rate is read from the invoice lines, so it is what was claimed rather than what was
agreed, and a funder with no line in a month is left out of it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_rate_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_billed_line(
    database: Database,
    *,
    minutes: int,
    amount_cents: int,
    issued_on: date = date(2026, 3, 15),
    number: str = "INV-0001",
    position: int = 1,
) -> None:
    """One invoice line, on its own invoice."""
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
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id=f"lin_{number}_{position}",
            invoice_id=f"inv_{number}",
            position=position,
            client_reference="CLI-0001",
            description="personal care",
            visits=4,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_the_rate_is_the_money_over_the_hours(database: Database, seeded: None) -> None:
    a_billed_line(database, minutes=600, amount_cents=24_000)

    trend = funder_rate_trend.funder_rate_trend(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = trend.rows[0]
    assert (row.funder_reference, row.minutes, row.amount_cents) == ("FUN-001", 600, 24_000)
    assert row.rate_cents == 2_400
    assert trend.rate_cents == 2_400


def test_two_months_read_apart(database: Database, seeded: None) -> None:
    a_billed_line(database, minutes=600, amount_cents=24_000, issued_on=date(2026, 2, 20))
    a_billed_line(
        database, minutes=600, amount_cents=21_000, issued_on=date(2026, 3, 20), number="INV-0002"
    )

    trend = funder_rate_trend.funder_rate_trend(
        database, start=date(2026, 2, 1), end=date(2026, 3, 31)
    )

    assert [row.rate_cents for row in trend.rows] == [2_400, 2_100]
    assert trend.rate_cents == 2_250


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_rate_trend.funder_rate_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-rate-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-rate-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No billing in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "funder-rate-trend",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines() == ["month,funder,minutes,amount_cents,rate_cents"]
