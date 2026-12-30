"""What an hour of a client's care leaves.

The money is the client margin report's own figures and the hours are the care delivered to that
client, so the two reports can never disagree about the money.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_hour_margin
from rotessa.errors import InputError
from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, amount_cents: int) -> None:
    """One invoice for the seeded client inside the window."""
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
            minutes_billed=600,
            subtotal_cents=amount_cents,
            tax_cents=0,
            total_cents=amount_cents,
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
            minutes=600,
            rate_cents=2_400,
            amount_cents=amount_cents,
            funded=True,
        ),
    )


def test_the_hour_is_the_clients_money_over_their_own_care(
    database: Database, seeded: None
) -> None:
    an_invoice(database, amount_cents=24_000)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = client_hour_margin.client_hour_margin(database, **WINDOW)

    row = report.rows[0]
    assert row.delivered_minutes == 600
    assert row.margin_cents == 9_000
    assert row.margin_per_hour_cents == 900
    assert report.margin_cents == 9_000


def test_a_client_with_no_delivered_care_has_no_hour(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)

    report = client_hour_margin.client_hour_margin(database, **WINDOW)

    assert report.rows[0].margin_per_hour_cents is None


def test_the_thinnest_hour_comes_first(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=6_000)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = client_hour_margin.client_hour_margin(database, **WINDOW)

    assert report.rows[0].margin_per_hour_cents == -900


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_hour_margin.client_hour_margin(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-hour-margin", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-hour-margin",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,delivered_minutes,billed_cents,pay_cents,"
        "margin_cents,margin_per_hour_cents"
    )
