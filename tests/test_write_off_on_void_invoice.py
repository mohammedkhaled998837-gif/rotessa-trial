"""Write-offs booked against a void invoice."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import write_off_on_void_invoice
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, WriteOff
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, invoice_id: str, number: str, state: InvoiceState) -> None:
    """One invoice in whatever state it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=state,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 3, 16),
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


def a_write_off(database: Database, *, write_off_id: str, invoice_id: str) -> None:
    """One balance given up on."""
    write_off_store.insert(
        database,
        WriteOff(
            id=write_off_id,
            invoice_id=invoice_id,
            amount_cents=3_000,
            reason="funder went quiet",
            written_off_on=date(2026, 3, 12),
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_write_off_on_a_void_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-X1", state=InvoiceState.VOID)
    a_write_off(database, write_off_id="wo_a", invoice_id="inv_a")

    report = write_off_on_void_invoice.write_off_on_void_invoice(database, **WINDOW)

    assert [row.write_off_id for row in report.rows] == ["wo_a"]
    assert report.amount_cents == 3_000


def test_a_write_off_on_an_issued_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-X2", state=InvoiceState.ISSUED)
    a_write_off(database, write_off_id="wo_b", invoice_id="inv_b")

    assert write_off_on_void_invoice.write_off_on_void_invoice(database, **WINDOW).rows == ()


def test_a_write_off_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_c", number="INV-X3", state=InvoiceState.VOID)
    a_write_off(database, write_off_id="wo_c", invoice_id="inv_c")

    assert (
        write_off_on_void_invoice.write_off_on_void_invoice(
            database, start=date(2026, 4, 1), end=date(2026, 4, 30)
        ).rows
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
            "write-off-on-void-invoice",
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
        "write-off-on-void-invoice",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "write_off_id,number,funder_reference,amount_cents,written_off_on,reason"
    )
