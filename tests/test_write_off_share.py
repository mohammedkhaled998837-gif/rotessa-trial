"""How much of the billing the agency gave up on, month by month.

The write-offs are read in the month they were issued and the billing in the month its
invoices were issued, and a month with no billing shows a dash rather than a share.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import write_off_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, WriteOff
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int) -> str:
    """One issued invoice for the month."""
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 3, 1),
            period_end=date(2026, 3, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 31),
            due_on=date(2026, 4, 30),
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    return "inv_1"


def a_write_off(database: Database, *, amount_cents: int, written_off_on: date) -> None:
    """One balance given up on."""
    write_off_store.insert(
        database,
        WriteOff(
            id=f"wo_{written_off_on.isoformat()}",
            invoice_id=an_invoice(database, amount_cents=40_000),
            amount_cents=amount_cents,
            reason="gone away",
            written_off_on=written_off_on,
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_share_is_the_write_offs_over_the_billing(database: Database, seeded: None) -> None:
    a_write_off(database, amount_cents=2_000, written_off_on=date(2026, 3, 20))

    report = write_off_share.write_off_share(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    month = report.months[0]
    assert (month.write_offs, month.written_off_cents) == (1, 2_000)
    assert month.billed_cents == 40_000
    assert month.share_bp == 500


def test_a_month_with_no_billing_shows_no_share(database: Database, seeded: None) -> None:
    report = write_off_share.write_off_share(
        database, start=date(2026, 1, 1), end=date(2026, 3, 31)
    )

    assert [month.share_bp for month in report.months] == [None, None, None]
    assert report.written_off_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        write_off_share.write_off_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "write-off-share", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == [
        {
            "month": "2026-03",
            "write_offs": 0,
            "written_off_cents": 0,
            "billed_cents": 0,
            "share_bp": None,
        }
    ]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "write-off-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == "month,write_offs,written_off_cents,billed_cents,share_bp"
    assert out.splitlines()[1] == "2026-03,0,0,0,"
