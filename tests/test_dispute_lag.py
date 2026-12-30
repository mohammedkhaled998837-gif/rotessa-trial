"""How long a funder's query takes to settle.

The lag runs from the day the query was opened to the day it was resolved, and the money is what
was held while it sat there.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_lag
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database) -> None:
    """One invoice the funder queried."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 2, 1),
            period_end=date(2026, 2, 28),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 3, 1),
            due_on=date(2026, 4, 1),
            minutes_billed=600,
            subtotal_cents=24_000,
            tax_cents=0,
            total_cents=24_000,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def a_dispute(
    database: Database,
    *,
    opened_on: date,
    resolved_on: date | None,
    outcome: str | None = "upheld",
    amount_cents: int = 4_000,
    key: str = "1",
) -> None:
    """One query against the invoice, settled or not."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=f"dis_{key}",
            invoice_id="inv_1",
            amount_cents=amount_cents,
            reason="short visit",
            opened_on=opened_on,
            resolved_on=resolved_on,
            outcome=outcome,
            note=None,
            created_at=CLOCK.now(),
            created_by="billing",
        ),
    )


def test_a_settled_dispute_carries_its_days(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_dispute(database, opened_on=date(2026, 2, 10), resolved_on=date(2026, 3, 10))

    report = dispute_lag.dispute_lag(database, **WINDOW)

    assert report.rows[0].invoice_number == "INV-0001"
    assert report.rows[0].days == 28
    assert report.rows[0].outcome == "upheld"
    assert report.median_days == 28
    assert report.amount_cents == 4_000


def test_a_dispute_still_open_is_not_in_the_list(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_dispute(database, opened_on=date(2026, 2, 10), resolved_on=None, outcome=None)

    assert dispute_lag.dispute_lag(database, **WINDOW).rows == ()


def test_the_outcomes_are_added_up_apart(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_dispute(database, opened_on=date(2026, 2, 10), resolved_on=date(2026, 3, 4), key="1")
    a_dispute(
        database,
        opened_on=date(2026, 2, 12),
        resolved_on=date(2026, 3, 20),
        outcome="credited",
        amount_cents=6_000,
        key="2",
    )

    report = dispute_lag.dispute_lag(database, **WINDOW)

    assert [row.invoice_number for row in report.rows] == ["INV-0001", "INV-0001"]
    assert report.by_outcome() == (("credited", 1, 6_000), ("upheld", 1, 4_000))
    assert report.median_days == 29


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        dispute_lag.dispute_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "dispute-lag", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "dispute-lag", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("invoice_number,amount_cents,opened_on,resolved_on,days,outcome")
