"""What the care beyond each cap was worth.

The minutes are the unfunded report's; the money is the funder's own rate applied to them,
which is what a contract review needs to see.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import unfunded_cost
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))


def an_unfunded_line(database: Database, *, minutes: int) -> None:
    """An invoice with one line of minutes the funder's cap did not cover."""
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
            description="personal care beyond the cap",
            visits=2,
            minutes=minutes,
            rate_cents=2_400,
            amount_cents=0,
            funded=False,
        ),
    )


def test_the_minutes_are_priced_at_the_funder_rate(database: Database, seeded: None) -> None:
    an_unfunded_line(database, minutes=120)

    report = unfunded_cost.unfunded_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    row = report.clients[0]
    assert (row.client_reference, row.funder_reference, row.minutes) == (
        "CLI-0001",
        "FUN-001",
        120,
    )
    assert row.value_cents == 4_800
    assert report.value_cents == 4_800


def test_a_funded_line_is_not_unfunded(database: Database, seeded: None) -> None:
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
            description="personal care",
            visits=4,
            minutes=600,
            rate_cents=2_400,
            amount_cents=24_000,
            funded=True,
        ),
    )

    report = unfunded_cost.unfunded_cost(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert report.clients == ()


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        unfunded_cost.unfunded_cost(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "unfunded-cost", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_prints_a_table(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "unfunded-cost", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert status == 0
    assert "No care beyond a cap in the window." in out


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "unfunded-cost", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines() == ["client,funder,invoices,minutes,value_cents"]
