"""What was given up on, month by month.

The month is the month the balance was written off, which is the day the decision was taken rather
than the day the invoice was issued.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import write_off_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, WriteOff
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database) -> None:
    """One invoice a balance could be given up on."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 2, 1),
            due_on=date(2026, 3, 1),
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


def a_write_off(
    database: Database, *, written_off_on: date, amount_cents: int, key: str = "1"
) -> None:
    """One balance the agency gave up on."""
    write_off_store.insert(
        database,
        WriteOff(
            id=f"wo_{key}",
            invoice_id="inv_1",
            amount_cents=amount_cents,
            reason="gone away",
            written_off_on=written_off_on,
            created_at=CLOCK.now(),
            created_by="billing",
        ),
    )


def test_each_month_is_added_up_apart(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_write_off(database, written_off_on=date(2026, 1, 20), amount_cents=5_000, key="1")
    a_write_off(database, written_off_on=date(2026, 3, 4), amount_cents=2_000, key="2")

    report = write_off_trend.write_off_trend(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 1, 1), date(2026, 3, 1)]
    assert [row.amount_cents for row in report.rows] == [5_000, 2_000]
    assert report.amount_cents == 7_000
    assert report.balances == 2


def test_a_window_with_no_write_off_has_no_rows(database: Database, seeded: None) -> None:
    assert write_off_trend.write_off_trend(database, **WINDOW).rows == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        write_off_trend.write_off_trend(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "write-off-trend", "--from", "2026-01-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "write-off-trend",
        "--from",
        "2026-01-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "month,balances,amount_cents"
