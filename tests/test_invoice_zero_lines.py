"""Invoice lines that bill nothing."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_zero_lines
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice_with_a_line(database: Database, *, minutes: int, amount_cents: int) -> None:
    """One issued invoice carrying a single line."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": "inv_zero",
                "number": "INV-zero",
                "funder_id": FUNDER_ID,
                "period_start": "2026-01-01",
                "period_end": "2026-01-07",
                "state": str(InvoiceState.ISSUED),
                "issued_on": "2026-01-08",
                "due_on": "2026-02-07",
                "minutes_billed": minutes,
                "subtotal_cents": amount_cents,
                "tax_cents": 0,
                "total_cents": amount_cents,
                "credited_cents": 0,
                "retained_cents": 0,
                "voided_on": None,
                "created_at": CLOCK.now().isoformat(),
                "updated_at": CLOCK.now().isoformat(),
            }
        ),
    )
    billing_store.add_line(
        database,
        billing_store.line_to_record(
            {
                "id": "line_zero",
                "invoice_id": "inv_zero",
                "position": 1,
                "client_reference": "CLI-0001",
                "description": "personal care",
                "visits": 1,
                "minutes": minutes,
                "rate_cents": 3000,
                "amount_cents": amount_cents,
                "funded": True,
            }
        ),
    )


def test_a_line_that_bills_nothing_is_listed(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, minutes=60, amount_cents=0)

    report = invoice_zero_lines.invoice_zero_lines(database)

    assert report.lines == 1
    assert report.rows[0].number == "INV-zero"
    assert report.rows[0].funder_reference == "FUN-001"


def test_a_line_that_bills_money_is_left_out(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, minutes=60, amount_cents=3000)

    assert invoice_zero_lines.invoice_zero_lines(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-zero-lines")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-zero-lines", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "number,funder_reference,client_reference,minutes,amount_cents"
