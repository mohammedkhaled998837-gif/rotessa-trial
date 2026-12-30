"""What each client made, month by month.

Billing is read from the invoice lines of the invoices issued in the month and the pay from the
care delivered in it, so a client with one side and not the other keeps the row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_margin_trend
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, VisitState
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_billed_month(database: Database, *, issued_on: date, amount_cents: int, number: str) -> None:
    """One issued invoice with a line for the seeded client."""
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
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id=f"lin_{number}",
            invoice_id=f"inv_{number}",
            position=1,
            client_reference="CLI-0001",
            description="personal care",
            visits=4,
            minutes=600,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def a_delivered_visit(database: Database, *, day_on: date, minutes: int) -> None:
    """A completed visit with the minutes that were delivered."""
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{day_on.isoformat()}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=day_on,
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


def test_each_month_reads_its_own_margin(database: Database, seeded: None) -> None:
    a_billed_month(database, issued_on=date(2026, 2, 28), amount_cents=24_000, number="INV-0001")
    a_delivered_visit(database, day_on=date(2026, 2, 3), minutes=600)
    a_billed_month(database, issued_on=date(2026, 3, 31), amount_cents=12_000, number="INV-0002")
    a_delivered_visit(database, day_on=date(2026, 3, 3), minutes=600)

    trend = client_margin_trend.client_margin_trend(
        database, start=date(2026, 2, 1), end=date(2026, 3, 31)
    )

    assert [(row.month_start.isoformat()[:7], row.margin_cents) for row in trend.rows] == [
        ("2026-02", 9_000),
        ("2026-03", -3_000),
    ]
    assert trend.margin_cents == 6_000


def test_a_client_cared_for_with_nothing_billed_keeps_the_row(
    database: Database, seeded: None
) -> None:
    a_delivered_visit(database, day_on=date(2026, 3, 3), minutes=120)

    trend = client_margin_trend.client_margin_trend(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31)
    )

    row = trend.rows[0]
    assert row.billed_cents == 0
    assert row.margin_bp is None


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_margin_trend.client_margin_trend(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-margin-trend", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-margin-trend",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines() == ["month,client,billed_cents,pay_cents,margin_cents"]
