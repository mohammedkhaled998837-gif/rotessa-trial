"""How long each contract's period waits to be billed.

The lag runs from the day the period ends to the day the invoice was issued, so a contract that is
always billed late is a wait the funder never sees and the agency pays for.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing_lag
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 4, 30)}


def an_invoice(
    database: Database,
    *,
    number: str,
    period_end: date,
    issued_on: date,
    total_cents: int = 24_000,
    state: InvoiceState = InvoiceState.ISSUED,
) -> None:
    """One invoice issued a number of days after its period closed."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{number}",
            number=number,
            funder_id=FUNDER_ID,
            period_start=period_end.replace(day=1),
            period_end=period_end,
            state=state,
            issued_on=issued_on,
            due_on=issued_on.replace(day=28),
            minutes_billed=600,
            subtotal_cents=total_cents,
            tax_cents=0,
            total_cents=total_cents,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )


def test_the_lag_runs_from_the_period_end_to_the_issue_day(
    database: Database, seeded: None
) -> None:
    an_invoice(
        database, number="INV-0001", period_end=date(2026, 3, 31), issued_on=date(2026, 4, 10)
    )

    report = billing_lag.billing_lag(database, **WINDOW)

    assert report.rows[0].funder_reference == "FUN-001"
    assert report.rows[0].median_days == 10
    assert report.rows[0].worst_days == 10
    assert report.median_days == 10


def test_the_median_is_the_middle_of_the_contracts_waits(database: Database, seeded: None) -> None:
    an_invoice(
        database, number="INV-0001", period_end=date(2026, 3, 31), issued_on=date(2026, 4, 2)
    )
    an_invoice(
        database, number="INV-0002", period_end=date(2026, 4, 30), issued_on=date(2026, 5, 20)
    )

    report = billing_lag.billing_lag(database, start=date(2026, 3, 1), end=date(2026, 5, 31))

    assert report.rows[0].invoices == 2
    assert report.rows[0].median_days == 11
    assert report.rows[0].worst_days == 20


def test_a_void_invoice_never_waited(database: Database, seeded: None) -> None:
    an_invoice(
        database,
        number="INV-0001",
        period_end=date(2026, 3, 31),
        issued_on=date(2026, 4, 10),
        state=InvoiceState.VOID,
    )

    rows = billing_lag.billing_lag(database, **WINDOW).rows
    assert [(r.invoices, r.median_days, r.billed_cents) for r in rows] == [(1, 10, 24_000)]


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        billing_lag.billing_lag(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "billing-lag", "--from", "2026-03-01", "--to", "2026-04-30")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "billing-lag", "--from", "2026-03-01", "--to", "2026-04-30", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == ("funder_reference,invoices,median_days,worst_days,billed_cents")
