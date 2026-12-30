"""Queries resolved before they were opened."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_resolved_before_opened
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str) -> None:
    """One issued invoice on the seeded funder."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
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


def a_dispute(
    database: Database, *, dispute_id: str, invoice_id: str, resolved_on: date | None
) -> None:
    """One query opened on the twelfth, resolved on whatever day it is given."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=dispute_id,
            invoice_id=invoice_id,
            amount_cents=4_000,
            reason="two visits queried",
            opened_on=date(2026, 3, 12),
            resolved_on=resolved_on,
            outcome=None if resolved_on is None else "released in full",
            note=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_query_resolved_before_it_was_opened_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-T1")
    a_dispute(database, dispute_id="dsp_a", invoice_id="inv_a", resolved_on=date(2026, 3, 5))

    report = dispute_resolved_before_opened.dispute_resolved_before_opened(database, **WINDOW)

    assert [row.dispute_id for row in report.rows] == ["dsp_a"]
    assert report.rows[0].days_backwards == 7
    assert report.amount_cents == 4_000


def test_a_query_resolved_after_it_was_opened_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-T2")
    a_dispute(database, dispute_id="dsp_b", invoice_id="inv_b", resolved_on=date(2026, 3, 20))

    assert (
        dispute_resolved_before_opened.dispute_resolved_before_opened(database, **WINDOW).rows == ()
    )


def test_an_open_query_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-T3")
    a_dispute(database, dispute_id="dsp_c", invoice_id="inv_c", resolved_on=None)

    assert (
        dispute_resolved_before_opened.dispute_resolved_before_opened(database, **WINDOW).rows == ()
    )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "dispute-resolved-before-opened",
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
        "dispute-resolved-before-opened",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "dispute_id,number,funder_reference,amount_cents,opened_on,resolved_on"
    )
