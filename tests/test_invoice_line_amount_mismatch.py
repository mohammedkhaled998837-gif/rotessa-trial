"""Invoice lines whose money is not their minutes at their rate."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_amount_mismatch
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str) -> None:
    """One issued invoice billing the window's first period."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 3, 29),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_line(
    database: Database,
    *,
    line_id: str,
    invoice_id: str,
    minutes: int,
    rate_cents: int,
    amount_cents: int,
) -> None:
    """One line with the minutes, rate and money it is given."""
    billing_store.add_line(
        database,
        InvoiceLine(
            id=line_id,
            invoice_id=invoice_id,
            position=0,
            client_reference="CLI-0001",
            description="personal care",
            visits=5,
            minutes=minutes,
            rate_cents=rate_cents,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_a_line_that_is_its_minutes_at_the_rate_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-Y1")
    a_line(
        database,
        line_id="lin_a",
        invoice_id="inv_a",
        minutes=600,
        rate_cents=2_400,
        amount_cents=24_000,
    )

    assert invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW).rows == ()


def test_a_line_paid_more_than_its_rate_gives_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-Y2")
    a_line(
        database,
        line_id="lin_b",
        invoice_id="inv_b",
        minutes=600,
        rate_cents=2_400,
        amount_cents=27_000,
    )

    report = invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW)

    assert [row.line_id for row in report.rows] == ["lin_b"]
    assert report.rows[0].expected_cents == 24_000
    assert report.over_cents == 3_000
    assert report.short_cents == 0


def test_a_line_paid_less_than_its_rate_gives_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-Y3")
    a_line(
        database,
        line_id="lin_c",
        invoice_id="inv_c",
        minutes=600,
        rate_cents=2_400,
        amount_cents=21_000,
    )

    report = invoice_line_amount_mismatch.invoice_line_amount_mismatch(database, **WINDOW)

    assert report.short_cents == 3_000
    assert report.over_cents == 0


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "invoice-line-amount-mismatch",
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
        "invoice-line-amount-mismatch",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "line_id,number,funder_reference,client_reference,minutes,rate_cents,amount_cents,"
        "expected_cents"
    )
