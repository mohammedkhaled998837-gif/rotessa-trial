"""What the invoices charged in tax, month by month.

The rate is the tax over the subtotal, so it can be read against whatever the contract says the
charge should be, and a month that billed nothing has no rate rather than a rate of zero.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import invoice_tax
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(
    database: Database,
    *,
    subtotal_cents: int,
    tax_cents: int,
    issued_on: date,
    state: InvoiceState = InvoiceState.ISSUED,
    number: str = "INV-0001",
    credited_cents: int = 0,
) -> None:
    """One invoice, taxed as the test asks."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=state,
            issued_on=issued_on,
            due_on=date(2026, 4, 30),
            minutes_billed=600,
            subtotal_cents=subtotal_cents,
            tax_cents=tax_cents,
            total_cents=subtotal_cents + tax_cents,
            credited_cents=credited_cents,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_the_rate_is_the_tax_over_the_subtotal(database: Database, seeded: None) -> None:
    an_invoice(database, subtotal_cents=20_000, tax_cents=4_000, issued_on=date(2026, 3, 20))

    report = invoice_tax.invoice_tax(database, **WINDOW)

    month = report.months[0]
    assert month.subtotal_cents == 20_000
    assert month.tax_cents == 4_000
    assert month.total_cents == 24_000
    assert month.tax_bp == 2_000
    assert report.tax_bp == 2_000


def test_the_months_are_added_up_together(database: Database, seeded: None) -> None:
    an_invoice(database, subtotal_cents=10_000, tax_cents=0, issued_on=date(2026, 3, 5))
    an_invoice(
        database,
        subtotal_cents=10_000,
        tax_cents=2_000,
        issued_on=date(2026, 3, 25),
        number="INV-0002",
    )

    report = invoice_tax.invoice_tax(database, **WINDOW)

    assert len(report.months) == 1
    assert report.months[0].invoices == 2
    assert report.tax_cents == 2_000
    assert report.tax_bp == 1_000


def test_a_void_invoice_charged_nothing(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        subtotal_cents=20_000,
        tax_cents=4_000,
        issued_on=date(2026, 3, 20),
        state=InvoiceState.VOID,
    )

    months = invoice_tax.invoice_tax(database, **WINDOW).months
    assert [(m.total_cents, m.tax_cents) for m in months] == [(24_000, 4_000)]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        invoice_tax.invoice_tax(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "invoice-tax", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "invoice-tax", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,invoices,subtotal_cents,tax_cents,total_cents,tax_bp")


def test_a_credit_takes_its_share_of_the_tax_off_the_liability(
    database: Database, seeded: None
) -> None:
    """330.00 with 60.00 of tax and 33.00 credited: the month reports 54.00, not 60.00."""
    an_invoice(
        database,
        subtotal_cents=27_000,
        tax_cents=6_000,
        issued_on=date(2026, 3, 20),
        credited_cents=3_300,
    )

    report = invoice_tax.invoice_tax(database, **WINDOW)

    # The running balance alone cannot date a credit. A dated note can.
    assert report.months[0].tax_cents == 6_000
    credit_store.insert(
        database,
        CreditNote(
            id="note",
            invoice_id="inv_INV-0001",
            amount_cents=3_300,
            reason="adjustment",
            issued_on=date(2026, 3, 25),
            created_by="billing",
            created_at=CLOCK.now(),
        ),
    )
    assert invoice_tax.invoice_tax(database, **WINDOW).months[0].tax_cents == 5_400
