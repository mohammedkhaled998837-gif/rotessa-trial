"""What is held in open queries, contract by contract.

A query is open while nothing has been resolved against it, and the money is claimed and not owed
until it settles.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import dispute_exposure
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceDispute
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

AS_OF = date(2026, 3, 31)


def an_invoice(database: Database) -> None:
    """One invoice a query can be raised against."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id="inv_1",
            number="INV-0001",
            funder_id=FUNDER_ID,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 1, 31),
            state=InvoiceState.ISSUED,
            issued_on=date(2026, 2, 1),
            due_on=date(2026, 3, 1),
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
    database: Database, *, opened_on: date, resolved_on: date | None, amount_cents: int, key: str
) -> None:
    """One query, open or settled."""
    dispute_store.insert(
        database,
        InvoiceDispute(
            id=f"dis_{key}",
            invoice_id="inv_1",
            amount_cents=amount_cents,
            reason="short visit",
            opened_on=opened_on,
            resolved_on=resolved_on,
            outcome="upheld" if resolved_on else None,
            note=None,
            created_at=CLOCK.now(),
            created_by="billing",
        ),
    )


def test_an_open_query_is_counted_against_its_contract(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_dispute(database, opened_on=date(2026, 3, 1), resolved_on=None, amount_cents=4_000, key="1")

    report = dispute_exposure.dispute_exposure(database, as_of=AS_OF)

    assert report.rows[0].funder_reference == "FUN-001"
    assert report.rows[0].disputes == 1
    assert report.rows[0].amount_cents == 4_000
    assert report.rows[0].oldest_days == 30
    assert report.amount_cents == 4_000


def test_a_settled_query_is_not_exposure(database: Database, seeded: None) -> None:
    an_invoice(database)
    a_dispute(
        database,
        opened_on=date(2026, 3, 1),
        resolved_on=date(2026, 3, 10),
        amount_cents=4_000,
        key="1",
    )

    assert dispute_exposure.dispute_exposure(database, as_of=AS_OF).rows == ()


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "dispute-exposure", "--as-of", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(capsys, "report", "dispute-exposure", "--as-of", "2026-03-31", "--csv")

    assert status == 0
    assert out.splitlines()[0] == "funder_reference,disputes,amount_cents,oldest_days"
