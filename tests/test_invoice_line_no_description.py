"""Invoice lines that claim money for nothing named."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_no_description
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice_with_a_line(database: Database, *, description: str) -> None:
    """One issued invoice carrying a single line."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": "inv_one",
                "number": "INV-1",
                "funder_id": FUNDER_ID,
                "period_start": "2026-03-02",
                "period_end": "2026-03-08",
                "state": str(InvoiceState.ISSUED),
                "issued_on": "2026-03-09",
                "due_on": "2026-04-08",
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
    billing_store.add_line(
        database,
        billing_store.line_to_record(
            {
                "id": "line_one",
                "invoice_id": "inv_one",
                "position": 1,
                "client_reference": "CLI-0001",
                "description": description,
                "visits": 1,
                "minutes": 60,
                "rate_cents": 3000,
                "amount_cents": 3000,
                "funded": True,
            }
        ),
    )


def test_a_line_with_no_description_is_listed(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, description="")

    report = invoice_line_no_description.invoice_line_no_description(database)

    assert report.lines == 1
    assert report.rows[0].number == "INV-1"


def test_a_described_line_is_left_out(database: Database, seeded: None) -> None:
    an_invoice_with_a_line(database, description="personal care")

    assert invoice_line_no_description.invoice_line_no_description(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-line-no-description")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-line-no-description", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("number,funder_reference,client_reference,minutes,amount_cents")
