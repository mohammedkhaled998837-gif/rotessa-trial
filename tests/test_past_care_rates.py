"""Care is priced at the rate of its own day in every report.

The carer goes from 15.00 to 20.00 an hour on 1 January and the contract from 24.00 to 40.00. Each
month has one day with 150 delivered minutes, 30 of them over the booking, and one missed hour.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import payroll
from rotessa.domain import rates as rate_rules
from rotessa.domain.cap_headroom import cap_headroom
from rotessa.domain.carer_margin import carer_margins
from rotessa.domain.client_cost import client_cost
from rotessa.domain.client_margin import client_margin
from rotessa.domain.client_margin_trend import client_margin_trend
from rotessa.domain.funder_margin import funder_margin
from rotessa.domain.funder_margin_trend import funder_margin_trend
from rotessa.domain.lost_visits import lost_visits
from rotessa.domain.rate_gap import rate_gap
from rotessa.domain.task_cost import task_costs
from rotessa.domain.task_margin import task_margins
from rotessa.domain.travel_cost import travel_cost
from rotessa.domain.unbilled_care import unbilled_care
from rotessa.domain.visit_overruns import visit_overruns
from rotessa.domain.visit_value import visit_value
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.factories import CARER_ID, CLIENT_ID, FUNDER_ID

CLOCK = FrozenClock(datetime(2027, 1, 20, 12, 0, tzinfo=timezone.utc))
DECEMBER = (date(2026, 12, 1), date(2026, 12, 31))
JANUARY = (date(2027, 1, 1), date(2027, 1, 31))
BOTH = (DECEMBER[0], JANUARY[1])


def a_visit_at(database: Database, day_on: date, hour: int, delivered: int | None) -> None:
    """One booked hour, delivered for the given minutes or missed."""
    done = delivered is not None
    visit_store.insert(
        database,
        Visit(
            id=f"vis_{day_on.isoformat()}_{hour}",
            client_id=CLIENT_ID,
            plan_visit_id=None,
            carer_id=CARER_ID,
            visit_date=day_on,
            window_start_minute=hour * 60,
            window_end_minute=(hour + 1) * 60,
            duration_minutes=60,
            task="personal care",
            required_skill=None,
            state=VisitState.COMPLETED if done else VisitState.MISSED,
            started_at=CLOCK.now() if done else None,
            completed_at=CLOCK.now() if done else None,
            minutes_delivered=delivered,
            outcome_note=None if done else "carer sickness",
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


@pytest.fixture
def raised(database: Database, seeded: None) -> Database:
    """A day of care in each month, and both raises from the first of January."""
    for day_on in (date(2026, 12, 15), date(2027, 1, 15)):
        a_visit_at(database, day_on, 9, 90)
        a_visit_at(database, day_on, 11, 60)
        a_visit_at(database, day_on, 13, None)
    payroll.schedule_rate(
        database,
        CLOCK,
        carer_reference="CAR-001",
        effective_from=JANUARY[0],
        pay_rate_cents=2_000,
        actor="payroll",
    )
    rate_rules.schedule_funder_rate(
        database,
        CLOCK,
        funder=party_store.get_funder(database, FUNDER_ID),
        effective_from=JANUARY[0],
        hourly_rate_cents=4_000,
        actor="billing",
    )
    return database


@pytest.mark.parametrize(("window", "pay"), [(DECEMBER, 3_750), (JANUARY, 5_000), (BOTH, 8_750)])
def test_pay_follows_the_day(raised: Database, window: tuple[date, date], pay: int) -> None:
    start, end = window
    assert carer_margins(raised, start=start, end=end).rows[0].pay_cents == pay
    assert client_cost(raised, start=start, end=end).clients[0].cost_cents == pay
    assert client_margin(raised, start=start, end=end).clients[0].pay_cents == pay
    assert funder_margin(raised, start=start, end=end).funders[0].pay_cents == pay
    assert task_costs(raised, start=start, end=end).rows[0].pay_cents == pay
    assert task_margins(raised, start=start, end=end).rows[0].pay_cents == pay


def test_the_month_trends_keep_each_month(raised: Database) -> None:
    start, end = BOTH
    clients = client_margin_trend(raised, start=start, end=end).rows
    funders = funder_margin_trend(raised, start=start, end=end).rows
    assert [row.pay_cents for row in clients] == [3_750, 5_000]
    assert [row.pay_cents for row in funders] == [3_750, 5_000]


@pytest.mark.parametrize(
    ("window", "hours", "overrun", "missed"),
    [
        (DECEMBER, 6_000, 1_200, 2_400),
        (JANUARY, 10_000, 2_000, 4_000),
        (BOTH, 16_000, 3_200, 6_400),
    ],
)
def test_the_contract_rate_follows_the_day(
    raised: Database, window: tuple[date, date], hours: int, overrun: int, missed: int
) -> None:
    start, end = window
    assert unbilled_care(raised, start=start, end=end).unbilled_value_cents == hours
    assert visit_overruns(raised, start=start, end=end).value_cents == overrun
    assert lost_visits(raised, start=start, end=end).value_cents == missed


def test_booked_visits_are_worth_the_rates_of_their_day(raised: Database) -> None:
    start, end = JANUARY
    band = next(row for row in visit_value(raised, start=start, end=end).bands if row.visits)
    assert (band.billed_cents, band.pay_cents) == (8_000, 4_000)


def test_the_hour_between_visits_costs_the_pay_of_its_day(raised: Database) -> None:
    start, end = BOTH
    # One hour on each side of the eleven o'clock visit, at 15.00 and then at 20.00.
    assert travel_cost(raised, start=start, end=end).cost_cents == 7_000


def test_the_rate_gap_reads_the_rate_the_care_was_given_at(raised: Database) -> None:
    rates = [
        rate_gap(raised, start=start, end=end).funders[0].hourly_rate_cents
        for start, end in (DECEMBER, JANUARY, BOTH)
    ]
    assert rates == [2_400, 4_000, 3_200]


def test_the_cap_is_valued_at_the_rate_of_the_day_asked_for(raised: Database) -> None:
    before = cap_headroom(raised, as_of=date(2026, 12, 31)).rows[0]
    after = cap_headroom(raised, as_of=date(2027, 1, 1)).rows[0]
    assert (before.hourly_rate_cents, after.hourly_rate_cents) == (2_400, 4_000)
