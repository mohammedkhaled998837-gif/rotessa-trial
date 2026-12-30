"""Days between two invoices that were never billed."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_period_gap
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(
    database: Database, *, invoice_id: str, number: str, period_start: date, period_end: date
) -> None:
    """One live invoice covering whatever days it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=period_start,
            period_end=period_end,
            state=InvoiceState.ISSUED,
            issued_on=period_end,
            due_on=date(2026, 4, 1),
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


def test_a_gap_between_two_invoices_is_listed(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_a",
        number="INV-B10",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 14),
    )
    an_invoice(
        database,
        invoice_id="inv_b",
        number="INV-B11",
        period_start=date(2026, 1, 20),
        period_end=date(2026, 1, 31),
    )

    report = invoice_period_gap.invoice_period_gap(database)

    assert report.gaps == 1
    assert report.rows[0].days == 5
    assert report.days == 5


def test_back_to_back_invoices_have_no_gap(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_c",
        number="INV-B12",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 14),
    )
    an_invoice(
        database,
        invoice_id="inv_d",
        number="INV-B13",
        period_start=date(2026, 1, 15),
        period_end=date(2026, 1, 28),
    )

    assert invoice_period_gap.invoice_period_gap(database).rows == ()


def test_an_invoice_covering_the_gap_closes_it(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_e",
        number="INV-B14",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 14),
    )
    an_invoice(
        database,
        invoice_id="inv_f",
        number="INV-B15",
        period_start=date(2026, 1, 20),
        period_end=date(2026, 1, 31),
    )
    an_invoice(
        database,
        invoice_id="inv_g",
        number="INV-B16",
        period_start=date(2026, 1, 15),
        period_end=date(2026, 1, 19),
    )

    assert invoice_period_gap.invoice_period_gap(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "invoice-period-gap"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-period-gap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,before_number,before_end,after_number,after_start,days"
    )
