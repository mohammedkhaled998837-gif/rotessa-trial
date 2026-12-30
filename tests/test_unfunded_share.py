"""How much of the care given is beyond the funder's cap, as a share.

The unfunded minutes are the ones the invoice lines say the cap did not cover and the delivered
minutes are the care actually delivered to that funder's clients.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import unfunded_share
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState, VisitState
from rotessa.store import billing as billing_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine, Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_unfunded_line(database: Database, *, minutes: int) -> None:
    """An invoice with a line of minutes the cap did not cover."""
    if billing_store.find_invoice(database, "INV-0001") is None:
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
                subtotal_cents=24_000,
                tax_cents=0,
                total_cents=24_000,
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
            description="beyond the cap",
            visits=2,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=0,
            funded=False,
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


def test_the_share_is_the_unfunded_minutes_over_the_delivered(
    database: Database, seeded: None
) -> None:
    an_unfunded_line(database, minutes=120)
    a_delivered_visit(database, minutes=600)

    report = unfunded_share.unfunded_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.funders[0]
    assert (row.funder_reference, row.unfunded_minutes, row.delivered_minutes) == (
        "FUN-001",
        120,
        600,
    )
    assert row.share_bp == 2_000


def test_a_funder_with_nothing_delivered_has_no_share(database: Database, seeded: None) -> None:
    report = unfunded_share.unfunded_share(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.funders == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        unfunded_share.unfunded_share(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "unfunded-share", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "unfunded-share", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["funder,unfunded_minutes,delivered_minutes,share_bp"]
