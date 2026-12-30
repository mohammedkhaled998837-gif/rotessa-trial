"""How much of each funder's billing they are holding back.

The money held is what is still retained on the last day of the window and the billing is what
was issued inside it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import retention_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int, retained_cents: int) -> None:
    """One issued invoice with money retained under the contract."""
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
            retained_cents=retained_cents,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_share_is_the_retention_over_the_billing(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=60_000, retained_cents=6_000)

    report = retention_share.retention_share(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = report.funders[0]
    assert (row.funder_reference, row.retained_cents, row.billed_cents) == (
        "FUN-001",
        6_000,
        60_000,
    )
    assert row.share_bp == 1_000
    assert report.retained_cents == 6_000


def test_a_funder_with_nothing_retained_keeps_a_zero(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=60_000, retained_cents=0)

    report = retention_share.retention_share(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    assert report.funders[0].retained_cents == 0
    assert report.funders[0].share_bp == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        retention_share.retention_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "retention-share", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "retention-share", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No retention or billing in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "retention-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,retained_cents,billed_cents,share_bp"]
