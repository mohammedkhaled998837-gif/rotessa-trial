"""What was written off, by the reason written down, month by month.

Each reason is read against the month it was written off in, and the share is of that month's whole
write-off.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import write_off_reasons
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, WriteOff
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def an_invoice(database: Database) -> str:
    """One issued invoice to write off against."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_write_off",
            number="INV-9100",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 1, 31),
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
    return "inv_write_off"


def a_write_off(
    database: Database, *, invoice_id: str, suffix: str, reason: str, amount: int, on: date
) -> None:
    """One write-off against an invoice."""
    write_off_store.insert(
        database,
        WriteOff(
            id=f"wo_{suffix}",
            invoice_id=invoice_id,
            amount_cents=amount,
            reason=reason,
            written_off_on=on,
            created_at=CLOCK.now(),
            created_by="desk",
        ),
    )


def test_each_reason_carries_its_share_of_the_month(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_write_off(
        database,
        invoice_id=invoice_id,
        suffix="a",
        reason="funder gone",
        amount=6_000,
        on=date(2026, 1, 9),
    )
    a_write_off(
        database,
        invoice_id=invoice_id,
        suffix="b",
        reason="funder gone",
        amount=2_000,
        on=date(2026, 1, 19),
    )
    a_write_off(
        database,
        invoice_id=invoice_id,
        suffix="c",
        reason="small balance",
        amount=2_000,
        on=date(2026, 1, 25),
    )

    report = write_off_reasons.write_off_reasons(database, **WINDOW)

    assert [(row.reason, row.amount_cents, row.write_offs) for row in report.rows] == [
        ("funder gone", 8_000, 2),
        ("small balance", 2_000, 1),
    ]
    assert report.rows[0].share == 0.8
    assert report.amount_cents == 10_000


def test_a_month_with_nothing_written_off_has_no_rows(database: Database, seeded: None) -> None:
    invoice_id = an_invoice(database)
    a_write_off(
        database,
        invoice_id=invoice_id,
        suffix="d",
        reason="funder gone",
        amount=1_000,
        on=date(2026, 2, 4),
    )

    report = write_off_reasons.write_off_reasons(database, **WINDOW)

    assert [row.month_start for row in report.rows] == [date(2026, 2, 1)]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        write_off_reasons.write_off_reasons(database, start=date(2026, 3, 1), end=date(2026, 2, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "write-off-reasons", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "write-off-reasons", "--from", "2026-01-01", "--to", "2026-02-28", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,reason,write_offs,amount_cents,month_total_cents,share"
