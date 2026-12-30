"""Which funder's money arrives, month by month.

A payment is counted in the month it was received and against the funder of the invoice it
settled, and a month with nothing from a funder is left out rather than shown at zero.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_cash_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database) -> str:
    """One issued invoice to settle."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 1),
            due_on=date(2026, 4, 1),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_payment(database: Database, *, amount_cents: int, received_on: date, key: str) -> None:
    """One receipt against the invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id=f"pay_{key}",
            invoice_id=an_invoice(database),
            amount_cents=amount_cents,
            received_on=received_on,
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="manager",
            created_at=CLOCK.now(),
        ),
    )


def test_a_receipt_is_counted_in_its_month_and_funder(database: Database, seeded: None) -> None:
    a_payment(database, amount_cents=24_000, received_on=date(2026, 3, 20), key="1")

    trend = funder_cash_trend.funder_cash_trend(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = trend.rows[0]
    assert (row.month_start, row.funder_reference, row.amount_cents) == (
        date(2026, 3, 1),
        "FUN-001",
        24_000,
    )
    assert trend.month_total(date(2026, 3, 1)) == 24_000
    assert trend.funders == 1


def test_a_month_with_nothing_is_left_out(database: Database, seeded: None) -> None:
    a_payment(database, amount_cents=24_000, received_on=date(2026, 3, 20), key="1")

    trend = funder_cash_trend.funder_cash_trend(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [row.month_start.isoformat()[:7] for row in trend.rows] == ["2026-03"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_cash_trend.funder_cash_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-cash-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-cash-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No money received in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "funder-cash-trend",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines() == ["month,funder,amount_cents"]
