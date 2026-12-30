"""What an hour of a contract's care leaves, contract by contract.

The money is the margin report's own figures and the hours are the care delivered to the
contract's clients, so the two reports can never disagree about the money.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import funder_hour_margin
from rotessa.errors import InputError
from rotessa.specs.enums import FunderStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Funder, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def an_invoice(database: Database, *, amount_cents: int, funder_id: str = FUNDER_ID) -> None:
    """One invoice the contract issued inside the window."""
    now = CLOCK.now()
    billing_store.insert_invoice(
        database,
        Invoice(
            id=f"inv_{funder_id}",
            number=f"INV-{funder_id}",
            funder_id=funder_id,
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


def a_second_contract(database: Database) -> str:
    """A second contract with a client of its own."""
    now = CLOCK.now()
    party_store.insert_funder(
        database,
        Funder(
            id="fun_2",
            reference="FUN-002",
            name="Housing Trust",
            hourly_rate_cents=2_000,
            funded_minutes_per_week=None,
            payment_terms_days=14,
            status=FunderStatus.ACTIVE,
            arrears_limit_cents=0,
            retained_bp=0,
            created_at=now,
            updated_at=now,
        ),
    )
    client = party_store.get_client(database, CLIENT_ID)
    party_store.insert_client(
        database,
        type(client)(
            id="cli_2",
            reference="CLI-0002",
            name="Omar Haddad",
            funder_id="fun_2",
            address_line1=client.address_line1,
            city=client.city,
            postcode=client.postcode,
            telephone=None,
            risk_flags="",
            status=client.status,
            created_at=now,
            updated_at=now,
        ),
    )
    return "cli_2"


def test_the_hour_is_the_contracts_money_over_its_own_care(
    database: Database, seeded: None
) -> None:
    an_invoice(database, amount_cents=24_000)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = funder_hour_margin.funder_hour_margin(database, **WINDOW)

    row = report.rows[0]
    assert row.delivered_minutes == 600
    assert row.billed_per_hour_cents == 2_400
    assert row.paid_per_hour_cents == 1_500
    assert row.margin_per_hour_cents == 900
    assert report.margin_per_hour_cents == 900


def test_a_contract_with_no_delivered_care_has_no_hour(database: Database, seeded: None) -> None:
    an_invoice(database, amount_cents=24_000)

    report = funder_hour_margin.funder_hour_margin(database, **WINDOW)

    assert report.rows[0].margin_per_hour_cents is None
    assert report.margin_per_hour_cents is None


def test_the_thinnest_hour_comes_first(database: Database, seeded: None) -> None:
    other_client = a_second_contract(database)
    an_invoice(database, amount_cents=24_000)
    an_invoice(database, amount_cents=6_000, funder_id="fun_2")
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 4),
        minutes=600,
        client_id=other_client,
        carer_id=CARER_ID,
    )

    report = funder_hour_margin.funder_hour_margin(database, **WINDOW)

    assert [row.funder_reference for row in report.rows] == ["FUN-002", "FUN-001"]
    assert report.rows[0].margin_per_hour_cents == -900
    assert report.rows[1].margin_per_hour_cents == 900


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        funder_hour_margin.funder_hour_margin(
            database, start=date(2026, 4, 1), end=date(2026, 3, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "funder-hour-margin", "--from", "2026-03-01", "--to", "2026-03-31"
    )

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "funder-hour-margin",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "funder_reference,delivered_minutes,billed_cents,pay_cents,margin_cents,"
        "billed_per_hour_cents,paid_per_hour_cents,margin_per_hour_cents"
    )
