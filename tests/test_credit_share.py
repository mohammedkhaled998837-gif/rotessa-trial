"""How much of each funder's billing was corrected away.

Both sides are read from the window's own dates, and a funder with credits and no billing in
the window has no share to give.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import credit_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database
from rotessa.store.records import CreditNote, Invoice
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


def a_credit(database: Database, *, amount_cents: int) -> None:
    """One credit note against the invoice."""
    credit_store.insert(
        database,
        CreditNote(
            id="crn_1",
            invoice_id=an_invoice(database, amount_cents=60_000),
            amount_cents=amount_cents,
            reason="visit cancelled",
            issued_on=date(2026, 3, 20),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_the_share_is_the_credits_over_the_billing(database: Database, seeded: None) -> None:
    a_credit(database, amount_cents=3_000)

    report = credit_share.credit_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.funders[0]
    assert (row.funder_reference, row.notes, row.credited_cents) == ("FUN-001", 1, 3_000)
    assert row.billed_cents == 60_000
    assert row.share_bp == 500


def test_a_funder_with_no_billing_has_no_share(database: Database, seeded: None) -> None:
    report = credit_share.credit_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.funders == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        credit_share.credit_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "credit-share", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "credit-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,notes,credited_cents,billed_cents,share_bp"]
