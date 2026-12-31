"""Invoices on the books with no day they went out."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_no_issue_date
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, invoice_id: str, state: str, issued_on: str | None) -> None:
    """One invoice in a given state, with or without an issue date."""
    billing_store.insert_invoice(
        database,
        billing_store.to_record(
            {
                "id": invoice_id,
                "number": f"INV-{invoice_id}",
                "funder_id": FUNDER_ID,
                "period_start": "2026-03-02",
                "period_end": "2026-03-08",
                "state": state,
                "issued_on": issued_on,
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


def test_an_issued_invoice_with_no_issue_date_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_undated", state="issued", issued_on=None)

    report = invoice_no_issue_date.invoice_no_issue_date(database)

    assert [row.number for row in report.rows] == ["INV-inv_undated"]
    assert report.rows[0].state == "issued"
    assert report.outstanding_cents == 3000


def test_a_dated_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_dated", state="issued", issued_on="2026-03-09")

    assert invoice_no_issue_date.invoice_no_issue_date(database).rows == ()


def test_a_draft_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_draft", state="draft", issued_on=None)

    assert invoice_no_issue_date.invoice_no_issue_date(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-no-issue-date")

    assert isinstance(rows, list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-no-issue-date", "--csv")

    assert status == 0
    assert out.splitlines()[0] == ("number,funder_reference,state,total_cents,outstanding_cents")
