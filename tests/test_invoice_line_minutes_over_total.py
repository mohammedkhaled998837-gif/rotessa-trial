"""Invoices whose lines claim more minutes than they carry."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_minutes_over_total
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, minutes_billed: int) -> None:
    """One issued invoice carrying whatever minutes it is given."""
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
            minutes_billed=minutes_billed,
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
    database: Database, *, line_id: str, invoice_id: str, position: int, minutes: int
) -> None:
    """One line on an invoice claiming whatever minutes it is given."""
    billing_store.add_line(
        database,
        InvoiceLine(
            id=line_id,
            invoice_id=invoice_id,
            position=position,
            client_reference="CLI-0001",
            description="personal care",
            visits=5,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=round(minutes * 2_400 / 60),
            funded=True,
        ),
    )


def test_an_invoice_whose_lines_claim_more_minutes_is_listed(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-M1", minutes_billed=600)
    a_line(database, line_id="lin_a", invoice_id="inv_a", position=0, minutes=400)
    a_line(database, line_id="lin_b", invoice_id="inv_a", position=1, minutes=400)

    report = invoice_line_minutes_over_total.invoice_line_minutes_over_total(database, **WINDOW)

    assert [row.invoice_id for row in report.rows] == ["inv_a"]
    assert report.excess_minutes == 200


def test_an_invoice_whose_lines_match_its_minutes_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-M2", minutes_billed=600)
    a_line(database, line_id="lin_c", invoice_id="inv_b", position=0, minutes=600)

    assert (
        invoice_line_minutes_over_total.invoice_line_minutes_over_total(database, **WINDOW).rows
        == ()
    )


def test_a_void_invoice_is_left_out(database: Database, seeded: None) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_c",
            number="INV-M3",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            state=InvoiceState.VOID,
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
    a_line(database, line_id="lin_d", invoice_id="inv_c", position=0, minutes=900)

    assert (
        invoice_line_minutes_over_total.invoice_line_minutes_over_total(database, **WINDOW).rows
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
            "invoice-line-minutes-over-total",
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
        "invoice-line-minutes-over-total",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_id,number,funder_reference,minutes_billed,on_the_lines,excess"
    )
