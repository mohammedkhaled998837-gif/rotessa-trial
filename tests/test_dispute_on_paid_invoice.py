"""Disputes opened on invoices that were already paid."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_on_paid_invoice
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, state: InvoiceState) -> None:
    """One invoice for the fortnight, paid or still owed."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-990",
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


def a_dispute(database: Database, *, dispute_id: str) -> None:
    """One dispute against that invoice."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=dispute_id,
            invoice_id="inv_1",
            amount_cents=2_500,
            reason="bank holiday rate queried",
            opened_on=date(2026, 1, 20),
            resolved_on=None,
            outcome=None,
            note=None,
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_dispute_on_a_paid_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.PAID)
    a_dispute(database, dispute_id="dis_1")

    report = dispute_on_paid_invoice.dispute_on_paid_invoice(database, **WINDOW)

    assert [row.dispute_id for row in report.rows] == ["dis_1"]
    assert report.amount_cents == 2_500


def test_a_dispute_on_an_unpaid_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.PART_PAID)
    a_dispute(database, dispute_id="dis_2")

    assert dispute_on_paid_invoice.dispute_on_paid_invoice(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        dispute_on_paid_invoice.dispute_on_paid_invoice(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "dispute-on-paid-invoice", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "dispute-on-paid-invoice",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "dispute_id,invoice_reference,funder_reference,opened_on,amount,reason"
    )
