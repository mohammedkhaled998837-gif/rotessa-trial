"""Invoices that do not add up to their own total."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_total_mismatch
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(
    database: Database,
    *,
    invoice_id: str,
    number: str,
    subtotal_cents: int,
    tax_cents: int,
    retained_cents: int,
    total_cents: int,
) -> None:
    """One issued invoice with the money it is given."""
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
            subtotal_cents=subtotal_cents,
            tax_cents=tax_cents,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=retained_cents,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_line(database: Database, *, line_id: str, invoice_id: str, amount_cents: int) -> None:
    """One line worth the money it is given."""
    billing_store.add_line(
        database,
        InvoiceLine(
            id=line_id,
            invoice_id=invoice_id,
            position=0,
            client_reference="CLI-0001",
            description="personal care",
            visits=5,
            minutes=600,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_an_invoice_that_adds_up_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_a",
        number="INV-T1",
        subtotal_cents=24_000,
        tax_cents=4_800,
        retained_cents=2_400,
        total_cents=26_400,
    )
    a_line(database, line_id="lin_a", invoice_id="inv_a", amount_cents=24_000)

    assert invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW).rows == ()


def test_a_recorded_retention_still_adds_up(database: Database, seeded: None) -> None:
    """44.00, no tax, 4.40 retained, 39.60 total: the page adds up, the retention is on it."""
    an_invoice(
        database,
        invoice_id="inv_b",
        number="INV-T2",
        subtotal_cents=4_400,
        tax_cents=0,
        retained_cents=440,
        total_cents=3_960,
    )
    a_line(database, line_id="lin_b", invoice_id="inv_b", amount_cents=4_400)

    assert invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW).rows == ()


def test_a_total_shortened_without_recording_the_retention_is_listed(
    database: Database, seeded: None
) -> None:
    """The bug this report exists for: the total is net of 4.40 that no column records."""
    an_invoice(
        database,
        invoice_id="inv_f",
        number="INV-T6",
        subtotal_cents=4_400,
        tax_cents=0,
        retained_cents=0,
        total_cents=3_960,
    )
    a_line(database, line_id="lin_f", invoice_id="inv_f", amount_cents=4_400)

    report = invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW)

    assert [row.number for row in report.rows] == ["INV-T6"]
    assert report.rows[0].difference_cents == 440
    assert report.over_cents == 440


def test_a_total_that_ignores_the_retention_is_listed(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_c",
        number="INV-T3",
        subtotal_cents=24_000,
        tax_cents=4_800,
        retained_cents=2_400,
        total_cents=28_800,
    )
    a_line(database, line_id="lin_c", invoice_id="inv_c", amount_cents=24_000)

    report = invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW)

    assert [row.number for row in report.rows] == ["INV-T3"]
    assert report.rows[0].difference_cents == -2_400
    assert report.short_cents == 2_400
    assert report.over_cents == 0


def test_a_subtotal_that_drifted_from_its_lines_is_listed(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_d",
        number="INV-T4",
        subtotal_cents=26_000,
        tax_cents=5_200,
        retained_cents=0,
        total_cents=31_200,
    )
    a_line(database, line_id="lin_d", invoice_id="inv_d", amount_cents=24_000)

    report = invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW)

    assert [row.number for row in report.rows] == ["INV-T4"]
    assert report.rows[0].subtotal_cents == 26_000
    assert report.rows[0].lines_total_cents == 24_000
    assert report.rows[0].difference_cents == -2_000


def test_a_void_invoice_claims_nothing_and_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_e",
        number="INV-T5",
        subtotal_cents=24_000,
        tax_cents=0,
        retained_cents=0,
        total_cents=1,
    )
    a_line(database, line_id="lin_e", invoice_id="inv_e", amount_cents=24_000)
    database.execute("UPDATE invoices SET state = 'void' WHERE id = ?", ("inv_e",))

    assert invoice_total_mismatch.invoice_total_mismatch(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "invoice-total-mismatch", "--from", "2026-03-01", "--to", "2026-03-31"
        ),
        list,
    )


def test_a_clean_window_exits_zero(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "invoice-total-mismatch", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "Every invoice adds up to its own total." in out


def test_an_invoice_that_does_not_add_up_exits_one(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    """A retention keyed into the total and not into its own column stops the run."""
    seed(capsys)
    a_completed_visit(capsys)
    built = run(
        capsys,
        "invoice",
        "build",
        "--funder",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
    )
    assert built[0] == 0, built[1] + built[2]
    number = json_ok(capsys, "invoice", "list")[0]["number"]
    issued = run(capsys, "invoice", "issue", number, "--on", "2026-03-09")
    assert issued[0] == 0, issued[1] + issued[2]
    with closing(sqlite3.connect(desk)) as connection:
        connection.execute("UPDATE invoices SET retained_cents = 440")
        connection.commit()

    status, out, _ = run(
        capsys, "report", "invoice-total-mismatch", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 1
    assert "INV-" in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "invoice-total-mismatch",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "number,subtotal_cents,lines_total_cents,tax_cents,retained_cents,total_cents,"
        "difference_cents"
    )
