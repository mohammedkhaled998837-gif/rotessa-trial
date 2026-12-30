"""How much of the money that came in went straight back out.

A month with no receipts keeps its row and shows a dash rather than a share.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, PaymentMethod
from rotessa.store import billing as billing_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Payment, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database) -> str:
    """One issued invoice for the month."""
    if billing_store.find_invoice(database, "INV-0001") is not None:
        return "inv_1"
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 31),
            due_on=date(2026, 4, 30),
            minutes_billed=600,
            subtotal_cents=20_000,
            tax_cents=0,
            total_cents=20_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_receipt(database: Database, *, amount_cents: int) -> None:
    """One payment received in the month."""
    payment_store.record_payment(
        database,
        Payment(
            id="pay_1",
            invoice_id=an_invoice(database),
            amount_cents=amount_cents,
            received_on=date(2026, 3, 10),
            method=PaymentMethod.BANK_TRANSFER,
            reference=None,
            actor="manager",
            created_at=CLOCK.now(),
        ),
    )


def a_refund(database: Database, *, amount_cents: int) -> None:
    """One refund sent back in the month."""
    refund_store.insert(
        database,
        Refund(
            id="ref_1",
            invoice_id=an_invoice(database),
            amount_cents=amount_cents,
            reason="overpaid",
            refunded_on=date(2026, 3, 20),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_share_is_the_refunds_over_the_receipts(database: Database, seeded: None) -> None:
    a_receipt(database, amount_cents=20_000)
    a_refund(database, amount_cents=4_000)

    report = refund_share.refund_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = report.months[0]
    assert (month.refunds, month.refunded_cents, month.received_cents) == (1, 4_000, 20_000)
    assert month.share_bp == 2_000


def test_a_month_with_no_receipts_has_no_share(database: Database, seeded: None) -> None:
    report = refund_share.refund_share(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.share_bp for month in report.months] == [None, None, None]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refund_share.refund_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "refund-share", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "refunds": 0,
            "refunded_cents": 0,
            "received_cents": 0,
            "share_bp": None,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "refund-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,refunds,refunded_cents,received_cents,share_bp"
    assert out.splitlines()[1] == "2026-03,0,0,0,"
