"""What was sent back to funders, by the reason written down, month by month.

Each reason is read against the month the money went back in; the share is of that month.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_reasons
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_invoice(database: Database) -> str:
    """One issued invoice to send money back against."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_refund",
            number="INV-9400",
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
    return "inv_refund"


def a_refund(
    database: Database, *, invoice_id: str, suffix: str, reason: str, amount: int, on: date
) -> None:
    """One refund against an invoice."""
    refund_store.insert(
        database,
        Refund(
            id=f"ref_{suffix}",
            invoice_id=invoice_id,
            amount_cents=amount,
            reason=reason,
            refunded_on=on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_each_reason_carries_its_share_of_the_month(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_refund(
        database,
        invoice_id=invoice_id,
        suffix="a",
        reason="double payment",
        amount=5_000,
        on=date(2026, 1, 8),
    )
    a_refund(
        database,
        invoice_id=invoice_id,
        suffix="b",
        reason="double payment",
        amount=5_000,
        on=date(2026, 1, 9),
    )
    a_refund(
        database,
        invoice_id=invoice_id,
        suffix="c",
        reason="hours disputed",
        amount=10_000,
        on=date(2026, 1, 14),
    )

    report = refund_reasons.refund_reasons(database, **WINDOW)

    assert [(row.reason, row.amount_cents, row.refunds) for row in report.rows] == [
        ("double payment", 10_000, 2),
        ("hours disputed", 10_000, 1),
    ]
    assert report.rows[0].share == 0.5
    assert report.amount_cents == 20_000


def test_a_month_with_nothing_sent_back_has_no_rows(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_refund(
        database,
        invoice_id=invoice_id,
        suffix="d",
        reason="hours disputed",
        amount=1_000,
        on=date(2026, 2, 3),
    )

    report = refund_reasons.refund_reasons(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 2, 1)]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refund_reasons.refund_reasons(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "refund-reasons", "--from", "2026-01-01", "--to", "2026-02-28")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "refund-reasons", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,reason,refunds,amount_cents,month_total_cents,share"
