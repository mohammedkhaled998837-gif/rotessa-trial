"""What each contract actually makes.

Billing is read from the invoices issued in the window and the cost from the care delivered
in it, so the margin is a figure for a period rather than a reconciliation of one invoice.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_margin
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, VisitState
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_invoice(database: Database, *, amount_cents: int) -> None:
    """One issued invoice claiming an amount."""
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
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def a_delivered_visit(database: Database, *, minutes: int) -> None:
    """A completed visit with the minutes that were delivered."""
    visit_store.insert(
        database,
        Visit(
            id="vis_1",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=date(2026, 3, 2),
            window_start_minute=9 * 60,
            window_end_minute=9 * 60 + minutes,
            duration_minutes=minutes,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED,
            started_at=CLOCK.now(),
            completed_at=CLOCK.now(),
            minutes_delivered=minutes,
            outcome_note="",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_the_margin_is_billing_less_pay(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)
    a_delivered_visit(database, minutes=600)

    report = funder_margin.funder_margin(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.funders[0]
    assert (row.billed_cents, row.pay_cents) == (24_000, 15_000)
    assert row.margin_cents == 9_000
    assert row.margin_bp == 3_750
    assert report.margin_cents == 9_000


def test_a_funder_that_only_spent_reads_as_a_loss(database: Database, seeded: None) -> None:
    a_delivered_visit(database, minutes=120)

    report = funder_margin.funder_margin(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.funders[0]
    assert row.billed_cents == 0
    assert row.margin_cents == -3_000
    assert row.margin_bp == 0


def test_the_best_margin_reads_first(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)
    a_delivered_visit(database, minutes=600)

    report = funder_margin.funder_margin(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert [row.funder_reference for row in report.funders] == ["FUN-001"]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_margin.funder_margin(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "funder-margin", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-margin", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No billing or delivered care in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "funder-margin", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,billed_cents,pay_cents,margin_cents,margin_bp"]
