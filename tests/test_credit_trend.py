"""What the agency gave back, month by month.

A credit is counted in the month it was issued and read against that month's billing, so a
small credit in a quiet month does not read as a catastrophe.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credit_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database) -> str:
    """One issued invoice to hang a credit on."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 15),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 15),
            due_on=date(2026, 4, 14),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_credit(database: Database, *, amount_cents: int, issued_on: date) -> None:
    """One credit note against the invoice."""
    credit_store.insert(
        database,
        CreditNote(
            id=f"crn_{issued_on.isoformat()}",
            invoice_id=an_invoice(database),
            amount_cents=amount_cents,
            reason="visit cancelled",
            issued_on=issued_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_a_credit_reads_against_the_month_it_was_issued_in(
    database: Database, seeded: None
) -> None:
    a_credit(database, amount_cents=2_400, issued_on=date(2026, 3, 20))

    trend = credit_trend.credit_trend(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    month = trend.months[0]
    assert (month.notes, month.credited_cents) == (1, 2_400)
    assert month.billed_cents == 24_000
    assert month.share_bp == 1_000
    assert trend.credited_cents == 2_400


def test_a_quiet_month_keeps_its_row(database: Database, seeded: None) -> None:
    trend = credit_trend.credit_trend(database, start=date(2026, 1, 1), end=date(2026, 3, 31))

    assert [month.month_start.isoformat()[:7] for month in trend.months] == [
        "2026-01",
        "2026-02",
        "2026-03",
    ]
    assert trend.notes == 0
    assert trend.months[0].share_bp == 0


def test_a_credit_outside_the_window_is_left_out(database: Database, seeded: None) -> None:
    a_credit(database, amount_cents=2_400, issued_on=date(2026, 2, 20))

    trend = credit_trend.credit_trend(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert trend.notes == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        credit_trend.credit_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credit-trend", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == [
        {
            "month": "2026-03",
            "notes": 0,
            "credited_cents": 0,
            "billed_cents": 0,
            "share_bp": 0,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "credit-trend", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,notes,credited_cents,billed_cents,share_bp"
    assert out.splitlines()[1] == "2026-03,0,0,0,0"
