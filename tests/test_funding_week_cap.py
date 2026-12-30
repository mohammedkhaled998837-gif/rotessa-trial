"""The funded-minutes cap is a cap on the week, and a week does not stop at a period boundary.

A week that runs from Monday 30 March to Sunday 5 April holds three visits; a cap of 120 minutes
is a cap on that week. Allocating the cap inside each invoice gave March its own 120 and April
another, so a week capped at 120 was billed at 180 and 60 of those minutes could never be
collected.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from rotessa.clock import FrozenClock
from rotessa.domain import funding
from rotessa.store.database import Database
from tests.factories import a_visit, seed_desk

CLOCK = FrozenClock(datetime(2026, 4, 6, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 30)
WEDNESDAY = date(2026, 4, 1)
FRIDAY = date(2026, 4, 3)


def three_visits_across_the_boundary(database: Database) -> None:
    """One week of care, split by the month end: Mon 30 March, Wed 1 April, Fri 3 April."""
    seed_desk(database, CLOCK.now(), cap=120)
    for day_on in (MONDAY, WEDNESDAY, FRIDAY):
        a_visit(database, CLOCK.now(), day_on=day_on, minutes=60)


def test_the_week_is_billed_at_its_cap_and_not_once_per_invoice(database: Database) -> None:
    three_visits_across_the_boundary(database)

    march = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
    )
    april = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
    )

    assert march.minutes_billed + april.minutes_billed == 120


def test_the_minutes_over_the_cap_are_billed_at_nothing(database: Database) -> None:
    three_visits_across_the_boundary(database)

    march = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
    )
    april = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
    )

    unfunded = sum(
        line.unfunded_minutes for draft in (march, april) for line, _amount in draft.lines
    )
    assert unfunded == 60


def test_the_money_follows_the_funded_minutes(database: Database) -> None:
    """Two hours at 24.00 an hour: the week is worth 48.00, not 72.00."""
    three_visits_across_the_boundary(database)

    march = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
    )
    april = funding.draft_for_funder(
        database,
        funder_reference="FUN-001",
        period_start=date(2026, 4, 1),
        period_end=date(2026, 4, 30),
    )

    assert march.subtotal_cents + april.subtotal_cents == 4_800
