"""Invoices whose instalments add up to less than they ask for."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import instalment_under_total
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database
from rotessa.store.records import Instalment, Invoice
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
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 4, 30),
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


def an_instalment(
    database: Database, *, instalment_id: str, invoice_id: str, sequence: int, amount_cents: int
) -> None:
    """One dated share of the invoice."""
    instalment_store.insert(
        database,
        Instalment(
            id=instalment_id,
            invoice_id=invoice_id,
            sequence=sequence,
            amount_cents=amount_cents,
            due_on=date(2026, 3, 20),
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_a_schedule_below_the_total_is_listed(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_a", number="INV-S4", total_cents=10_000)
    an_instalment(
        database, instalment_id="ins_a", invoice_id="inv_a", sequence=1, amount_cents=4_000
    )
    an_instalment(
        database, instalment_id="ins_b", invoice_id="inv_a", sequence=2, amount_cents=4_000
    )

    report = instalment_under_total.instalment_under_total(database, **WINDOW)

    assert [row.invoice_id for row in report.rows] == ["inv_a"]
    assert report.short_cents == 2_000


def test_a_schedule_that_adds_up_is_left_out(database: Database, seeded: None) -> None:
    an_invoice(database, invoice_id="inv_b", number="INV-S5", total_cents=10_000)
    an_instalment(
        database, instalment_id="ins_c", invoice_id="inv_b", sequence=1, amount_cents=5_000
    )
    an_instalment(
        database, instalment_id="ins_d", invoice_id="inv_b", sequence=2, amount_cents=5_000
    )

    assert instalment_under_total.instalment_under_total(database, **WINDOW).rows == ()


def test_a_schedule_on_a_void_invoice_is_left_out(database: Database, seeded: None) -> None:
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_c",
            number="INV-S6",
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.VOID,
            issued_on=date(2026, 3, 2),
            due_on=date(2026, 4, 30),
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
    an_instalment(
        database, instalment_id="ins_e", invoice_id="inv_c", sequence=1, amount_cents=2_000
    )

    assert instalment_under_total.instalment_under_total(database, **WINDOW).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(
        json_ok(
            capsys, "report", "instalment-under-total", "--from", "2026-03-01", "--to", "2026-03-31"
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
        "instalment-under-total",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "invoice_id,number,funder_reference,total_cents,scheduled_cents,short_cents"
    )
