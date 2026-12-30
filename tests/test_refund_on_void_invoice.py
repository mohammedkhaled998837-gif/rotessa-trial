"""Refunds sent back against a void invoice."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import refund_on_void_invoice
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Refund
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, state: InvoiceState) -> None:
    """One invoice in whatever state it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=state,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 3, 16),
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


def a_refund(database: Database, *, refund_id: str, invoice_id: str) -> None:
    """One refund against an invoice."""
    refund_store.insert(
        database,
        Refund(
            id=refund_id,
            invoice_id=invoice_id,
            amount_cents=2_500,
            reason="overpaid visit",
            refunded_on=date(2026, 3, 12),
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_refund_on_a_void_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-F1", state=InvoiceState.VOID)
    a_refund(database, refund_id="ref_a", invoice_id="inv_a")

    report = refund_on_void_invoice.refund_on_void_invoice(database, **WINDOW)

    assert [row.refund_id for row in report.rows] == ["ref_a"]
    assert report.amount_cents == 2_500


def test_a_refund_on_an_issued_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-F2", state=InvoiceState.ISSUED)
    a_refund(database, refund_id="ref_b", invoice_id="inv_b")

    assert refund_on_void_invoice.refund_on_void_invoice(database, **WINDOW).rows == ()


def test_a_refund_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-F3", state=InvoiceState.VOID)
    a_refund(database, refund_id="ref_c", invoice_id="inv_c")

    assert (
        refund_on_void_invoice.refund_on_void_invoice(
            database, start=date(2026, 4, 1), end=date(2026, 4, 30)
        ).rows
        == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "refund-on-void-invoice", "--from", "2026-03-01", "--to", "2026-03-31"
        ),
        list,
    )


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "refund-on-void-invoice",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "refund_id,number,funder_reference,amount_cents,refunded_on,reason"
    )
