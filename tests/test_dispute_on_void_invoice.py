"""Queries held against a void invoice."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_on_void_invoice
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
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


def a_dispute(database: Database, *, dispute_id: str, invoice_id: str) -> None:
    """One open query against an invoice."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=dispute_id,
            invoice_id=invoice_id,
            amount_cents=4_000,
            reason="two visits queried",
            opened_on=date(2026, 3, 12),
            resolved_on=None,
            outcome=None,
            note=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_query_on_a_void_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-Q1", state=InvoiceState.VOID)
    a_dispute(database, dispute_id="dsp_a", invoice_id="inv_a")

    report = dispute_on_void_invoice.dispute_on_void_invoice(database, **WINDOW)

    assert [row.dispute_id for row in report.rows] == ["dsp_a"]
    assert report.amount_cents == 4_000


def test_a_query_on_an_issued_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-Q2", state=InvoiceState.ISSUED)
    a_dispute(database, dispute_id="dsp_b", invoice_id="inv_b")

    assert dispute_on_void_invoice.dispute_on_void_invoice(database, **WINDOW).rows == ()


def test_a_query_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-Q3", state=InvoiceState.VOID)
    a_dispute(database, dispute_id="dsp_c", invoice_id="inv_c")

    assert (
        dispute_on_void_invoice.dispute_on_void_invoice(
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
            capsys,
            "report",
            "dispute-on-void-invoice",
            "--from",
            "2026-03-01",
            "--to",
            "2026-03-31",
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
        "dispute-on-void-invoice",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "dispute_id,number,funder_reference,amount_cents,opened_on,reason"
    )
