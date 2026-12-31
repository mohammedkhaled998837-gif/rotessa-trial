"""Invoices that went out with no date to pay them by."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_no_due
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, invoice_id: str, due_on: str | None) -> None:
    """One issued invoice, with or without a due date."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": invoice_id,
                "number": f"INV-{invoice_id}",
                "funder_id": FUNDER_ID,
                "period_start": "2026-01-01",
                "period_end": "2026-01-07",
                "state": str(InvoiceState.ISSUED),
                "issued_on": "2026-01-08",
                "due_on": due_on,
                "minutes_billed": 60,
                "subtotal_cents": 3000,
                "tax_cents": 0,
                "total_cents": 3000,
                "credited_cents": 0,
                "retained_cents": 0,
                "voided_on": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def test_an_invoice_with_no_due_date_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_nodue", due_on=None)

    report = invoice_no_due.invoice_no_due(database)

    assert [row.number for row in report.rows] == ["INV-inv_nodue"]
    assert report.rows[0].funder_reference == "FUN-001"
    assert report.outstanding_cents == 3000


def test_an_invoice_with_a_due_date_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_dated", due_on="2026-02-07")

    assert invoice_no_due.invoice_no_due(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-no-due")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-no-due", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "number,funder_reference,issued_on,total_cents,outstanding_cents"
    )
