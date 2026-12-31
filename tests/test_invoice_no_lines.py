"""Issued invoices that claim money without saying what for."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_no_lines
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, invoice_id: str, state: InvoiceState) -> None:
    """One invoice in a given state."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": invoice_id,
                "number": f"INV-{invoice_id}",
                "funder_id": FUNDER_ID,
                "period_start": "2026-01-01",
                "period_end": "2026-01-07",
                "state": str(state),
                "issued_on": "2026-01-08",
                "due_on": "2026-02-07",
                "minutes_billed": 0,
                "subtotal_cents": 0,
                "tax_cents": 0,
                "total_cents": 0,
                "credited_cents": 0,
                "retained_cents": 0,
                "voided_on": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )


def test_an_issued_invoice_with_no_lines_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_empty", state=InvoiceState.ISSUED)

    report = invoice_no_lines.invoice_no_lines(database)

    assert [row.number for row in report.rows] == ["INV-inv_empty"]
    assert report.rows[0].funder_reference == "FUN-001"


def test_a_draft_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_draft", state=InvoiceState.DRAFT)

    assert invoice_no_lines.invoice_no_lines(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-no-lines")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-no-lines", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "number,funder_reference,issued_on,total_cents"
