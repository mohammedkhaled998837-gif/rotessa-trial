"""Invoice lines that bill a client whose care was paused."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_line_over_pause
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import CLIENT_ID, FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str) -> None:
    """One issued invoice for the first half of March."""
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
            subtotal_cents=12_000,
            tax_cents=0,
            total_cents=12_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_line(database: Database, *, line_id: str, invoice_id: str) -> None:
    """One line on the invoice for the seeded client."""
    billing_store.add_line(
        database,
        InvoiceLine(
            id=line_id,
            invoice_id=invoice_id,
            position=0,
            client_reference="CLI-0001",
            description="personal care",
            visits=10,
            minutes=600,
            rate_cents=1_200,
            amount_cents=12_000,
            funded=True,
        ),
    )


def a_pause(database: Database, *, starts_on: date, ends_on: date) -> None:
    """A stretch the client's care is paused."""
    database.execute(
        "INSERT INTO client_pauses (id, client_id, starts_on, ends_on, reason, created_at, "
        "created_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            f"pau_{starts_on.isoformat()}",
            CLIENT_ID,
            starts_on.isoformat(),
            ends_on.isoformat(),
            "in hospital",
            CLOCK.now().isoformat(),
            "desk",
        ),
    )


def test_a_line_billing_a_paused_period_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-P1")
    a_line(database, line_id="lin_a", invoice_id="inv_a")
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 5))
    a_pause(database, starts_on=date(2026, 3, 5), ends_on=date(2026, 3, 9))

    report = invoice_line_over_pause.invoice_line_over_pause(database, **WINDOW)

    assert [row.line_id for row in report.rows] == ["lin_a"]
    assert report.clients == 1


def test_a_line_billing_a_period_with_no_pause_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-P2")
    a_line(database, line_id="lin_b", invoice_id="inv_b")
    a_pause(database, starts_on=date(2026, 4, 5), ends_on=date(2026, 4, 9))

    assert invoice_line_over_pause.invoice_line_over_pause(database, **WINDOW).rows == ()


def test_a_pause_that_ends_the_day_before_the_period_is_left_out(
    database: Database, seeded: None
) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-P3")
    a_line(database, line_id="lin_c", invoice_id="inv_c")
    a_pause(database, starts_on=date(2026, 2, 20), ends_on=date(2026, 2, 28))

    assert invoice_line_over_pause.invoice_line_over_pause(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys,
            "report",
            "invoice-line-over-pause",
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
        "invoice-line-over-pause",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "line_id,number,funder_reference,client_reference,minutes,starts_on,ends_on,"
        "period_start,period_end"
    )
