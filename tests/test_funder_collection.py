"""How much of what each funder was billed actually arrived.

Both sides are read from the window's own dates, and a funder with one side and not the other
keeps their row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_collection
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int) -> str:
    """One issued invoice for the window."""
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
            due_on=date(2026, 4, 1),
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


def a_payment(database: Database, *, amount_cents: int) -> None:
    """One receipt in the window."""
    payment_store.record_payment(
        database,
        Payment(
            id="pay_1",
            invoice_id=an_invoice(database, amount_cents=24_000),
            amount_cents=amount_cents,
            received_on=date(2026, 3, 20),
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="manager",
            created_at=CLOCK.now(),
        ),
    )


def test_the_share_is_collected_over_issued(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)
    a_payment(database, amount_cents=18_000)

    report = funder_collection.funder_collection(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.funders[0]
    assert (row.funder_reference, row.issued_cents, row.collected_cents) == (
        "FUN-001",
        24_000,
        18_000,
    )
    assert row.share_bp == 7_500
    assert report.share_bp == 7_500


def test_money_beyond_the_window_s_billing_reads_over_a_hundred_percent(
    database: Database, seeded: None
) -> None:
    a_payment(database, amount_cents=30_000)

    report = funder_collection.funder_collection(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.funders[0]
    assert (row.issued_cents, row.collected_cents) == (24_000, 30_000)
    assert row.share_bp == 12_500


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_collection.funder_collection(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-collection", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-collection", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No billing or receipts in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-collection", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,issued_cents,collected_cents,share_bp"]
