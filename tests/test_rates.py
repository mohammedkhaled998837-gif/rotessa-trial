"""A rate change prices the care delivered after it, and nothing before it."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, funding, parties, rates
from rotessa.errors import InputError
from rotessa.store import audit as audit_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))


def funder_rate_on(database: Database, day_on: date, *, fallback_cents: int) -> int:
    """The funder's rate in force on a day."""
    return rate_store.rate_on(
        database, rate_store.FUNDER_SCHEDULE, "fun_1", day_on, fallback_cents=fallback_cents
    )


def funder_schedule(database: Database) -> list[object]:
    """The funder's scheduled rates, oldest first."""
    return list(
        rate_store.schedule_for(
            database, rate_store.FUNDER_SCHEDULE, "fun_1", rate_store.funder_rate
        )
    )


MONDAY = date(2026, 3, 2)


def add_rate(
    database: Database,
    *,
    day_on: date,
    rate: int,
    funder_reference: str = "FUN-001",
    actor: str = "billing",
    note: str = "",
) -> None:
    """Schedule one rate, the way the billing desk does at a contract change."""
    funder = parties.require_funder(database, funder_reference)
    rates.schedule_funder_rate(
        database,
        CLOCK,
        funder=funder,
        effective_from=day_on,
        hourly_rate_cents=rate,
        note=note,
        actor=actor,
    )


def test_before_any_scheduled_rate_the_funder_rate_applies(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    assert (
        rate_store.rate_on(
            database, rate_store.FUNDER_SCHEDULE, "fun_1", MONDAY, fallback_cents=2_400
        )
        == 2_400
    )


def test_the_newest_rate_that_has_started_is_the_one_in_force(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    add_rate(database, day_on=date(2026, 4, 1), rate=2_550)
    add_rate(database, day_on=date(2026, 4, 15), rate=2_700)
    fallback = 2_400
    assert (
        rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            "fun_1",
            date(2026, 3, 31),
            fallback_cents=fallback,
        )
        == 2_400
    )
    assert (
        rate_store.rate_on(
            database, rate_store.FUNDER_SCHEDULE, "fun_1", date(2026, 4, 1), fallback_cents=fallback
        )
        == 2_550
    )
    assert (
        rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            "fun_1",
            date(2026, 4, 14),
            fallback_cents=fallback,
        )
        == 2_550
    )
    assert (
        rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            "fun_1",
            date(2026, 4, 15),
            fallback_cents=fallback,
        )
        == 2_700
    )


def test_a_rate_change_splits_the_invoice_by_delivery_day(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=None)
    a_visit(database, CLOCK.now(), day_on=date(2026, 4, 1), minutes=60)
    a_visit(database, CLOCK.now(), day_on=date(2026, 4, 8), minutes=60)
    add_rate(database, day_on=date(2026, 4, 6), rate=3_000)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
        actor="billing",
    )
    # one hour at 24.00 before the change, one at 30.00 after it
    assert invoice.total_cents == 2_400 + 3_000


def test_a_second_rate_on_the_same_day_is_refused(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    add_rate(database, day_on=date(2026, 4, 1), rate=2_550)
    with pytest.raises(InputError):
        add_rate(database, day_on=date(2026, 4, 1), rate=2_600)


def test_a_rate_must_be_positive(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    with pytest.raises(InputError):
        add_rate(database, day_on=date(2026, 4, 1), rate=0)


def test_an_unknown_funder_cannot_have_a_rate(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    with pytest.raises(InputError):
        add_rate(database, day_on=date(2026, 4, 1), rate=2_550, funder_reference="FUN-999")


def test_the_schedule_is_listed_oldest_first(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    for day_on, rate in (
        (date(2026, 5, 1), 2_800),
        (date(2026, 4, 1), 2_550),
    ):
        add_rate(database, day_on=day_on, rate=rate)
    schedule = rate_store.schedule_for(
        database, rate_store.FUNDER_SCHEDULE, "fun_1", rate_store.funder_rate
    )
    assert [item.effective_from for item in schedule] == [date(2026, 4, 1), date(2026, 5, 1)]


def test_a_scheduled_rate_is_written_to_the_audit_trail(database: Database) -> None:
    seed_desk(database, CLOCK.now())
    add_rate(database, day_on=date(2026, 4, 1), rate=2_550, note="annual uplift")
    entries = audit_store.recent(database, limit=10)
    assert any(entry.action == "funder.rate" for entry in entries)


def test_the_funding_cap_is_spent_in_delivery_order(database: Database) -> None:
    seed_desk(database, CLOCK.now(), cap=60)
    early = a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=45)
    late = a_visit(database, CLOCK.now(), day_on=MONDAY + timedelta(days=1), minutes=45)
    allocated = funding.allocate([late, early], cap_per_week=60)
    by_id = {item.visit.id: item for item in allocated}
    assert by_id[early.id].funded_minutes == 45
    assert by_id[late.id].funded_minutes == 15
    assert by_id[late.id].unfunded_minutes == 30
