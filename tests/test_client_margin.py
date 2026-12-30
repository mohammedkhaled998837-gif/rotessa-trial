"""What each client makes, once the pay is taken off.

Billing is read from the invoice lines and the pay from the delivered care, so a client with
one side and not the other keeps their row.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_margin
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, VisitState
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def a_billed_client(database: Database, *, amount_cents: int) -> None:
    """An issued invoice with one line for the seeded client."""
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
    billing_store.add_line(
        database,
        InvoiceLine(
            id="lin_1",
            invoice_id="inv_1",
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
    a_billed_client(database, amount_cents=24_000)
    a_delivered_visit(database, minutes=600)

    report = client_margin.client_margin(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.client_reference, row.client_name) == ("CLI-0001", "Ada Mensah")
    assert (row.billed_cents, row.pay_cents, row.margin_cents) == (24_000, 15_000, 9_000)
    assert row.margin_bp == 3_750


def test_a_client_cared_for_with_nothing_billed_keeps_their_row(
    database: Database, seeded: None
) -> None:
    a_delivered_visit(database, minutes=120)

    report = client_margin.client_margin(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert row.billed_cents == 0
    assert row.margin_cents == -3_000
    assert report.margin_cents == -3_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_margin.client_margin(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "client-margin", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-margin", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No billing or delivered care in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "client-margin", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,name,billed_cents,pay_cents,margin_cents,margin_bp"]
