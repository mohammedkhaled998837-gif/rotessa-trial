"""Refunds sent on invoices that were written off."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_after_write_off
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, state: InvoiceState) -> None:
    """One invoice for the fortnight, written off or still owed."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-400",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=state,
            issued_on=date(2026, 1, 15),
            due_on=date(2026, 2, 14),
            minutes_billed=600,
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_refund(database: Database, *, refund_id: str) -> None:
    """One refund sent against that invoice."""
    refund_store.insert(
        database,
        Refund(
            id=refund_id,
            invoice_id="inv_1",
            amount_cents=2_000,
            reason="double charged for the bank holiday",
            refunded_on=date(2026, 1, 22),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_refund_on_a_written_off_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.WRITTEN_OFF)
    a_refund(database, refund_id="ref_1")

    report = refund_after_write_off.refund_after_write_off(database, **WINDOW)

    assert [row.refund_id for row in report.rows] == ["ref_1"]
    assert report.rows[0].invoice_reference == "INV-400"
    assert report.amount_cents == 2_000


def test_a_refund_on_a_live_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.PART_PAID)
    a_refund(database, refund_id="ref_2")

    assert refund_after_write_off.refund_after_write_off(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        refund_after_write_off.refund_after_write_off(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "refund-after-write-off",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "refund-after-write-off",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "refund_id,invoice_reference,funder_reference,refunded_on,amount,reason"
    )
