"""Credit notes issued against invoices that were withdrawn."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credit_on_void_invoice
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, state: InvoiceState) -> None:
    """One invoice for the fortnight, live or withdrawn."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-800",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 14),
            state=state,
            issued_on=date(2026, 1, 15),
            due_on=date(2026, 2, 14),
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


def a_credit(database: Database, *, credit_id: str) -> None:
    """One credit note against that invoice."""
    credit_store.insert(
        database,
        CreditNote(
            id=credit_id,
            invoice_id="inv_1",
            amount_cents=1_500,
            reason="short visit",
            issued_on=date(2026, 1, 22),
            created_at=CLOCK.now(),
            created_by="office",
        ),
    )


def test_a_credit_on_a_void_invoice_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.VOID)
    a_credit(database, credit_id="cr_1")

    report = credit_on_void_invoice.credit_on_void_invoice(database, **WINDOW)

    assert [row.credit_id for row in report.rows] == ["cr_1"]
    assert report.rows[0].invoice_reference == "INV-800"
    assert report.amount_cents == 1_500


def test_a_credit_on_a_live_invoice_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, state=InvoiceState.ISSUED)
    a_credit(database, credit_id="cr_2")

    assert credit_on_void_invoice.credit_on_void_invoice(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        credit_on_void_invoice.credit_on_void_invoice(
            database, start=date(2026, 2, 1), end=date(2026, 1, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "credit-on-void-invoice", "--from", "2026-01-01", "--to", "2026-01-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "credit-on-void-invoice",
        "--from",
        "2026-01-01",
        "--to",
        "2026-01-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "credit_id,invoice_reference,funder_reference,issued_on,amount,reason"
    )
