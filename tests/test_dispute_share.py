"""How much of each funder's billing is being argued about.

The disputed money is what is still open on the last day of the window, and the billing is what
was issued inside it.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int) -> str:
    """One issued invoice for the month."""
    if billing_store.find_invoice(database, "INV-0001") is not None:
        return "inv_1"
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


def a_dispute(database: Database, *, amount_cents: int) -> None:
    """One open dispute against the invoice."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id="dsp_1",
            invoice_id=an_invoice(database, amount_cents=60_000),
            amount_cents=amount_cents,
            reason="hours queried",
            opened_on=date(2026, 3, 10),
            resolved_on=None,
            outcome=None,
            note="",
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_share_is_the_disputes_over_the_billing(database: Database, seeded: None) -> None:
    a_dispute(database, amount_cents=6_000)

    report = dispute_share.dispute_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.funders[0]
    assert (row.funder_reference, row.disputes, row.disputed_cents) == ("FUN-001", 1, 6_000)
    assert row.billed_cents == 60_000
    assert row.share_bp == 1_000


def test_nothing_in_dispute_reads_as_empty(database: Database, seeded: None) -> None:
    report = dispute_share.dispute_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.funders == ()
    assert report.disputed_cents == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        dispute_share.dispute_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "dispute-share", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "dispute-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,disputes,disputed_cents,billed_cents,share_bp"]
