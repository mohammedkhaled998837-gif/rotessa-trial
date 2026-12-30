"""Invoices whose lines add up to more than they ask for."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_over_total
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, total_cents: int) -> None:
    """One issued invoice asking for whatever total it is given."""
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
            subtotal_cents=total_cents,
            tax_cents=0,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_line(
    database: Database, *, line_id: str, invoice_id: str, position: int, amount_cents: int
) -> None:
    """One line on an invoice."""
    billing_store.add_line(
        database,
        InvoiceLine(
            id=line_id,
            invoice_id=invoice_id,
            position=position,
            client_reference="CLI-0001",
            description="personal care",
            visits=5,
            minutes=300,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_an_invoice_whose_lines_add_up_to_more_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-L1", total_cents=10_000)
    a_line(database, line_id="lin_a", invoice_id="inv_a", position=0, amount_cents=6_000)
    a_line(database, line_id="lin_b", invoice_id="inv_a", position=1, amount_cents=5_000)

    report = invoice_line_over_total.invoice_line_over_total(database, **WINDOW)

    assert [row.invoice_id for row in report.rows] == ["inv_a"]
    assert report.excess_cents == 1_000


def test_an_invoice_whose_lines_add_up_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-L2", total_cents=10_000)
    a_line(database, line_id="lin_c", invoice_id="inv_b", position=0, amount_cents=10_000)

    assert invoice_line_over_total.invoice_line_over_total(database, **WINDOW).rows == ()


def test_a_void_invoice_is_left_out(database: Database, seeded: None) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_c",
            number="INV-L3",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 14),
            state=InvoiceState.VOID,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 3, 29),
            minutes_billed=600,
            subtotal_cents=10_000,
            tax_cents=0,
            total_cents=10_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    a_line(database, line_id="lin_d", invoice_id="inv_c", position=0, amount_cents=11_000)

    assert invoice_line_over_total.invoice_line_over_total(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "invoice-line-over-total",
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
        "invoice-line-over-total",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_id,number,funder_reference,total_cents,billed_cents,excess_cents"
    )
