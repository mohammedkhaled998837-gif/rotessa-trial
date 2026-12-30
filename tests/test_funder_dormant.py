"""Which funders had no invoice issued in the window.

A funder counts as dormant when the desk still holds them and no invoice was issued in the window.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_dormant
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 1, 31)}


def an_invoice(database: Database, *, issued_on: date) -> None:
    """One issued invoice for the seeded funder."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_dormant",
            number="INV-9800",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=date(2026, 2, 28),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_a_funder_with_no_invoice_is_dormant(database: Database, seeded: None) -> None:
    report = funder_dormant.funder_dormant(database, **WINDOW)

    assert report.funders_on_books == 1
    assert report.dormant == 1
    assert report.share == 1.0


def test_a_funder_with_an_invoice_is_not_dormant(database: Database, seeded: None) -> None:
    an_invoice(database, issued_on=date(2026, 1, 31))

    report = funder_dormant.funder_dormant(database, **WINDOW)

    assert report.rows == ()
    assert report.share == 0.0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_dormant.funder_dormant(database, start=date(2026, 2, 1), end=date(2026, 1, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "funder-dormant", "--from", "2026-01-01", "--to", "2026-01-31")

    assert [row["funder_reference"] for row in rows]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-dormant", "--from", "2026-01-01", "--to", "2026-01-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "funder_reference"
