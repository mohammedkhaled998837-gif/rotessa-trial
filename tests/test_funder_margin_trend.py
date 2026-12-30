"""
What each contract made, month by month. Billing is the invoices issued in the month and the
pay is the care delivered in it, which are the two dates the other margin reports use.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_margin_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, number: str, issued_on: date, amount_cents: int) -> None:
    """One invoice for the seeded contract."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=issued_on.replace(day=1),
            period_end=issued_on,
            state=InvoiceState.ISSUED,
            issued_on=issued_on,
            due_on=issued_on,
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_each_month_is_read_apart(database: Database, seeded: None) -> None:
    an_invoice(database, number="1", issued_on=date(2026, 1, 31), amount_cents=24_000)
    an_invoice(database, number="2", issued_on=date(2026, 3, 31), amount_cents=12_000)
    a_visit(database, CLOCK.now(), day_on=date(2026, 1, 12), minutes=600)

    report = funder_margin_trend.funder_margin_trend(database, **WINDOW)

    january = report.rows[0]
    assert january.month_start == date(2026, 1, 1)
    assert january.billed_cents == 24_000
    assert january.pay_cents == 15_000
    assert january.margin_cents == 9_000
    assert report.margin_cents == 21_000


def test_a_window_with_no_money_has_no_rows(database: Database, seeded: None) -> None:
    assert funder_margin_trend.funder_margin_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_margin_trend.funder_margin_trend(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-margin-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "funder-margin-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("funder_reference,month,billed_cents,pay_cents,margin_cents")
