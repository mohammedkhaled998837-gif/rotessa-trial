"""Live invoices for one funder that claim overlapping days."""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_period_overlap
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(
    database: Database,
    *,
    invoice_id: str,
    number: str,
    period_start: date,
    period_end: date,
    state: InvoiceState = InvoiceState.ISSUED,
) -> None:
    """One invoice covering whatever days it is given."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id=invoice_id,
            number=number,
            funder_id=FUNDER_ID,
            period_start=period_start,
            period_end=period_end,
            state=state,
            issued_on=period_end,
            due_on=date(2026, 3, 1),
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


def test_a_month_with_a_fortnight_inside_it_is_listed(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_m",
        number="INV-900",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 31),
    )
    an_invoice(
        database,
        invoice_id="inv_f",
        number="INV-901",
        period_start=date(2026, 1, 5),
        period_end=date(2026, 1, 18),
    )

    report = invoice_period_overlap.invoice_period_overlap(database)

    assert report.pairs == 1
    assert report.rows[0].funder_reference == "FUN-001"
    assert report.claimed_cents == 24_000


def test_back_to_back_periods_are_not_an_overlap(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_a",
        number="INV-902",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 14),
    )
    an_invoice(
        database,
        invoice_id="inv_b",
        number="INV-903",
        period_start=date(2026, 1, 15),
        period_end=date(2026, 1, 28),
    )

    assert invoice_period_overlap.invoice_period_overlap(database).rows == ()


def test_a_void_invoice_does_not_overlap(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        invoice_id="inv_c",
        number="INV-904",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 31),
    )
    an_invoice(
        database,
        invoice_id="inv_d",
        number="INV-905",
        period_start=date(2026, 1, 5),
        period_end=date(2026, 1, 18),
        state=InvoiceState.VOID,
    )

    assert invoice_period_overlap.invoice_period_overlap(database).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    assert isinstance(json_ok(capsys, "report", "invoice-period-overlap"), list)


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "invoice-period-overlap", "--csv")

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,first_number,first_start,first_end,second_number,second_start,"
        "second_end,claimed"
    )
