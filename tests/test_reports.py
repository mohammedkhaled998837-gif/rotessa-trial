"""Reports: cover rate, missed visits, utilisation and ageing."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, money_reports, reports
from rotessa.errors import InputError
from rotessa.specs.enums import (
    VisitState,
)
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


def test_cover_counts_scheduled_covered_and_missed(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED)
    a_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=1), state=VisitState.MISSED)
    rows = reports.cover(database, start=MONDAY, end=MONDAY + timedelta(days=6))
    assert len(rows) == 1
    assert rows[0].scheduled == 2
    assert rows[0].covered == 2
    assert rows[0].completed == 1
    assert rows[0].missed == 1
    assert rows[0].cover_bp == 10_000


def test_missed_lists_the_recorded_reason(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.MISSED)
    rows = reports.missed(database, start=MONDAY, end=MONDAY)
    assert len(rows) == 1
    assert rows[0].reason == "carer sickness"
    assert rows[0].client_reference == "CLI-0001"


def test_utilisation_compares_delivered_to_contracted(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED, minutes=300)
    rows = reports.utilisation(database, start=MONDAY, end=MONDAY)
    assert rows[0].delivered_minutes == 300
    # The carer joined on 16 March. The earlier delivery predates the contract.
    assert rows[0].contracted_minutes == 0
    assert rows[0].utilisation_bp == 0
    joined = CLOCK.today()
    a_visit(database, CLOCK.now(), day_on=joined, minutes=300)
    row = reports.utilisation(database, start=joined, end=joined)[0]
    assert row.contracted_minutes == 129
    assert row.utilisation_bp == 23_256


def test_unfunded_minutes_come_from_the_invoice_lines(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=30)
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED, minutes=60)
    billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    assert money_reports.unfunded_minutes(database, start=MONDAY, end=MONDAY) == 30


def test_ageing_buckets_an_overdue_invoice(database: Database, seeded: None) -> None:
    a_visit(database, CLOCK.now(), day_on=MONDAY, state=VisitState.COMPLETED, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY,
        actor="billing",
    )
    billing.issue_invoice(database, CLOCK, number=invoice.number, actor="billing", issued_on=MONDAY)
    # Issued on the hire date with 30-day terms, so it is 15 days late here.
    buckets = money_reports.ageing(database, as_of=MONDAY + timedelta(days=45))
    by_label = {bucket.label: bucket for bucket in buckets}
    assert by_label["1-30 days"].invoice_count == 1
    assert by_label["1-30 days"].due_cents == 2_400
    later = money_reports.ageing(database, as_of=MONDAY + timedelta(days=75))
    assert {bucket.label: bucket.invoice_count for bucket in later}["31-60 days"] == 1


def test_reports_refuse_a_backwards_window(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        reports.cover(database, start=MONDAY, end=MONDAY - timedelta(days=1))
