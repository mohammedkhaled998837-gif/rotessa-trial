"""The clients whose billed hour is not the hour their contract pays.

The billed figure comes from the invoice lines issued in the window and the contract figure from
the rate in force at the end of it, so a line built before a rate change is a drift rather than an
error.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import rate_drift
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_billed_line(database: Database, *, minutes: int, rate_cents: int) -> None:
    """One invoice for the seeded client, billed at a rate of the test's choosing."""
    now = CLOCK.now()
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
            minutes_billed=minutes,
            subtotal_cents=round(minutes * rate_cents / 60),
            tax_cents=0,
            total_cents=round(minutes * rate_cents / 60),
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )
    billing_store.add_line(
        database,
        InvoiceLine(
            id="line_1",
            invoice_id="inv_1",
            position=1,
            client_reference="CLI-0001",
            description="personal care",
            visits=1,
            minutes=minutes,
            rate_cents=rate_cents,
            amount_cents=round(minutes * rate_cents / 60),
            funded=True,
        ),
    )


def test_a_client_billed_under_its_contract_shows_the_drift(
    database: Database, seeded: None
) -> None:
    a_billed_line(database, minutes=600, rate_cents=1_800)

    report = rate_drift.rate_drift(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].billed_per_hour_cents == 1_800
    assert report.rows[0].contract_rate_cents == 2_400
    assert report.rows[0].drift_cents == -600
    assert report.under_charged == report.rows
    assert report.minutes == 600


def test_a_client_billed_at_its_contract_rate_is_not_listed(
    database: Database, seeded: None
) -> None:
    a_billed_line(database, minutes=600, rate_cents=2_400)

    assert rate_drift.rate_drift(database, **WINDOW).rows == ()


def test_a_client_billed_over_its_contract_shows_a_positive_drift(
    database: Database, seeded: None
) -> None:
    a_billed_line(database, minutes=600, rate_cents=3_000)

    report = rate_drift.rate_drift(database, **WINDOW)

    assert report.rows[0].drift_cents == 600
    assert report.under_charged == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rate_drift.rate_drift(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "rate-drift", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "rate-drift", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,minutes,billed_cents,contract_rate_cents,"
        "billed_per_hour_cents,drift_cents"
    )
