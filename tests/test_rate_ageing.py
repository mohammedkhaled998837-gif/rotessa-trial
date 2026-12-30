"""How long each rate has stood, and the money that ran through it.

The age comes from the rate schedule, which is dated; the money comes from the invoices a
contract issued and the care a carer delivered, which are the two things the rate prices.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payroll, rate_ageing
from rotessa.domain import rates as rate_rules
from rotessa.errors import InputError
from rotessa.specs.enums import FunderStatus, InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database
from rotessa.store.records import Funder, Invoice
from tests.cli_harness import json_ok, run, seed
from tests.factories import FUNDER_ID, Window, a_visit

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_funder_rate(database: Database, *, day_on: date, cents: int) -> None:
    """Schedule a change to what the seeded contract pays."""
    funder = party_store.get_funder(database, FUNDER_ID)
    rate_rules.schedule_funder_rate(
        database,
        CLOCK,
        funder=funder,
        effective_from=day_on,
        hourly_rate_cents=cents,
        actor="billing",
    )


def a_carer_rate(database: Database, *, day_on: date, cents: int) -> None:
    """Schedule a change to what the seeded carer earns."""
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=day_on,
        pay_rate_cents=cents,
        actor="payroll",
    )


def a_second_funder(database: Database) -> None:
    """A second contract, so two rates can be read against each other."""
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


def an_invoice(database: Database, *, amount_cents: int, issued_on: date) -> None:
    """One invoice the contract issued inside the window."""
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
            issued_on=issued_on,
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


def test_a_rate_that_has_never_moved_has_no_age(database: Database, seeded: None) -> None:
    report = rate_ageing.funder_rate_ageing(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["FUN-001"]
    assert report.rows[0].last_changed_on is None
    assert report.rows[0].days_since_change(as_of=WINDOW["end"]) is None
    assert report.oldest_days is None


def test_the_age_is_counted_from_the_day_the_rate_changed(database: Database, seeded: None) -> None:
    a_funder_rate(database, day_on=date(2026, 3, 1), cents=2_500)

    report = rate_ageing.funder_rate_ageing(database, **WINDOW)

    assert report.rows[0].rate_cents == 2_500
    assert report.rows[0].days_since_change(as_of=WINDOW["end"]) == 30
    assert report.oldest_days == 30


def test_the_money_beside_the_rate_is_what_the_contract_billed(
    database: Database, seeded: None
) -> None:
    an_invoice(database, amount_cents=24_000, issued_on=date(2026, 3, 20))

    report = rate_ageing.funder_rate_ageing(database, **WINDOW)

    assert report.rows[0].money_in_window_cents == 24_000
    assert report.money_in_window_cents == 24_000


def test_the_rate_that_has_stood_longest_comes_first(database: Database, seeded: None) -> None:
    a_second_funder(database)
    a_funder_rate(database, day_on=date(2025, 1, 6), cents=2_300)
    other = party_store.get_funder(database, "fun_2")
    rate_rules.schedule_funder_rate(
        database,
        CLOCK,
        funder=other,
        effective_from=date(2026, 3, 10),
        hourly_rate_cents=2_000,
        actor="billing",
    )

    report = rate_ageing.funder_rate_ageing(database, **WINDOW)

    assert [row.reference for row in report.rows] == ["FUN-001", "FUN-002"]


def test_the_carer_side_reads_the_pay_the_delivered_care_carried(
    database: Database, seeded: None
) -> None:
    a_carer_rate(database, day_on=date(2026, 2, 1), cents=1_800)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=600)

    report = rate_ageing.carer_rate_ageing(database, **WINDOW)

    assert report.side == "carer"
    assert report.rows[0].reference == "CAR-001"
    assert report.rows[0].rate_cents == 1_800
    assert report.rows[0].money_in_window_cents == 18_000


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rate_ageing.rate_ageing(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_a_side_that_does_not_exist_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        rate_ageing.rate_ageing(database, side="client", **WINDOW)


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "rate-ageing", "--from", "2026-03-01", "--to", "2026-03-31")

    assert [row["reference"] for row in rows] == ["FUN-001"]
    assert rows[0]["days_since_change"] is None


def test_the_carer_side_is_asked_for_on_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys,
        "report",
        "rate-ageing",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--side",
        "carer",
    )

    assert [row["reference"] for row in rows] == ["CAR-0001"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "rate-ageing", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "reference,name,rate_cents,last_changed_on,days_since_change,money_in_window_cents"
    )
