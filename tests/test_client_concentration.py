"""How much of the billing one client carries.

The money is the invoice lines issued in the window, so the shares add up to what the window
billed rather than to what one report happened to include.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_concentration
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Invoice, InvoiceLine
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, lines: list[tuple[str, int]]) -> None:
    """One invoice with a line per client, in cents."""
    now = CLOCK.now()
    total = sum(amount for _, amount in lines)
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
            subtotal_cents=total,
            tax_cents=0,
            total_cents=total,
            credited_cents=0,
            retained_cents=0,
            created_at=now,
            updated_at=now,
        ),
    )
    for position, (reference, amount) in enumerate(lines, start=1):
        billing_store.add_line(
            database,
            InvoiceLine(
                id=f"line_{position}",
                invoice_id="inv_1",
                position=position,
                client_reference=reference,
                description="personal care",
                visits=1,
                minutes=300,
                rate_cents=2_400,
                amount_cents=amount,
                funded=True,
            ),
        )


def a_second_client(database: Database) -> None:
    """A second client on the same contract, so two shares can be read."""
    now = CLOCK.now()
    client = party_store.get_client(database, "cli_1")
    party_store.insert_client(
        database,
        type(client)(
            id="cli_2",
            reference="CLI-0002",
            name="Omar Haddad",
            funder_id=FUNDER_ID,
            address_line1=client.address_line1,
            city=client.city,
            postcode=client.postcode,
            telephone=None,
            risk_flags="",
            status=ClientStatus.ACTIVE,
            created_at=now,
            updated_at=now,
        ),
    )


def test_a_client_share_is_its_billing_over_the_windows(database: Database, seeded: None) -> None:
    an_invoice(database, lines=[("CLI-0001", 30_000)])

    report = client_concentration.client_concentration(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].billed_cents == 30_000
    assert report.top_share_bp == 10_000
    assert report.billed_cents == 30_000


def test_the_biggest_client_comes_first(database: Database, seeded: None) -> None:
    a_second_client(database)
    an_invoice(database, lines=[("CLI-0001", 10_000), ("CLI-0002", 30_000)])

    report = client_concentration.client_concentration(database, **WINDOW)

    assert [row.client_reference for row in report.rows] == ["CLI-0002", "CLI-0001"]
    assert report.top_share_bp == 7_500
    assert len(report.carrying(share_bp=5_000)) == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        client_concentration.client_concentration(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "client-concentration", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "client-concentration",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == "client_reference,billed_cents,minutes,share_bp"
