"""Disputes raised before their invoice existed."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_before_issue
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, issued_on: date) -> None:
    """One issued invoice with whatever issue day it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=date(2026, 3, 30),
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


def a_dispute(database: Database, *, dispute_id: str, invoice_id: str, opened_on: date) -> None:
    """One open query against an invoice."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=dispute_id,
            invoice_id=invoice_id,
            amount_cents=4_000,
            reason="two visits queried",
            opened_on=opened_on,
            resolved_on=None,
            outcome=None,
            note=None,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_dispute_opened_before_the_invoice_was_issued_is_listed(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-D1", issued_on=date(2026, 3, 10))
    a_dispute(database, dispute_id="dsp_a", invoice_id="inv_a", opened_on=date(2026, 3, 4))

    report = dispute_before_issue.dispute_before_issue(database, **WINDOW)

    assert [row.dispute_id for row in report.rows] == ["dsp_a"]
    assert report.rows[0].days_early == 6
    assert report.amount_cents == 4_000


def test_a_dispute_opened_after_the_invoice_was_issued_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-D2", issued_on=date(2026, 3, 4))
    a_dispute(database, dispute_id="dsp_b", invoice_id="inv_b", opened_on=date(2026, 3, 10))

    assert dispute_before_issue.dispute_before_issue(database, **WINDOW).rows == ()


def test_a_dispute_opened_on_the_issue_day_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-D3", issued_on=date(2026, 3, 6))
    a_dispute(database, dispute_id="dsp_c", invoice_id="inv_c", opened_on=date(2026, 3, 6))

    assert dispute_before_issue.dispute_before_issue(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "dispute-before-issue", "--from", "2026-03-01", "--to", "2026-03-31"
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
        "dispute-before-issue",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "dispute_id,number,funder_reference,amount_cents,opened_on,issued_on"
    )
