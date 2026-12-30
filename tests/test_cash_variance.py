"""What should have arrived against what did, month by month.

The two sides are read from their own dates, so what was due in a month and what arrived in
it are not the same invoices.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import cash_variance
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, due_on: date, amount_cents: int) -> str:
    """One issued invoice due on a day, written once however many payments a test adds."""
    if billing_store.find_invoice(database, "INV-0001") is not None:
        return "inv_1"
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
            due_on=due_on,
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_payment(database: Database, *, amount_cents: int, received_on: date) -> None:
    """One receipt against the invoice."""
    payment_store.record_payment(
        database,
        Payment(
            id="pay_1",
            invoice_id=an_invoice(database, due_on=date(2026, 3, 31), amount_cents=24_000),
            amount_cents=amount_cents,
            received_on=received_on,
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="manager",
            created_at=CLOCK.now(),
        ),
    )


def test_the_gap_is_what_arrived_less_what_was_expected(database: Database, seeded: None) -> None:
    an_invoice(database, due_on=date(2026, 3, 31), amount_cents=24_000)
    a_payment(database, amount_cents=20_000, received_on=date(2026, 3, 28))

    report = cash_variance.cash_variance(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = report.months[0]
    assert (month.still_due_cents, month.received_cents) == (4_000, 20_000)
    assert month.gap_cents == 16_000
    assert month.gap_bp == 40_000
    assert report.gap_cents == 16_000


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    report = cash_variance.cash_variance(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in report.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert report.still_due_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        cash_variance.cash_variance(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "cash-variance", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "still_due_cents": 0,
            "received_cents": 0,
            "gap_cents": 0,
            "gap_bp": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "cash-variance", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,still_due_cents,received_cents,gap_cents,gap_bp"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
