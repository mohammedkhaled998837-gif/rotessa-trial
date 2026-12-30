"""What a week under the floor is worth, at the rate the contract pays.

A funder that agrees a weekly floor is agreeing to pay for those minutes whether or not the
agency delivered them. Where the delivered minutes fall short, the difference is money the
contract allows the agency to bill, and nobody bills it because nobody adds it up.

Each week is priced at the rate in force on the day the week starts, not the rate today, so a
rise that came in mid-window is not applied to weeks that ran before it. The money is rounded
half up per week, and the total is the sum of the weeks rather than a rounded sum, so the figure
matches the lines a person would bill.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain import contract_week, parties
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FloorWeek:
    """One week's shortfall and what it is worth."""

    funder_reference: str
    week_start: date
    shortfall_minutes: int
    rate_cents: int
    value_cents: int


@dataclass(frozen=True, slots=True)
class FloorTopupReport:
    """Every week in the window that came in under the floor."""

    start: date
    end: date
    rows: tuple[FloorWeek, ...]

    @property
    def weeks(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.shortfall_minutes for row in self.rows)

    @property
    def value_cents(self) -> int:
        """The sum of the weeks, never a rounded total."""
        return sum(row.value_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def price_minutes(minutes: int, rate_cents: int) -> int:
    """What a number of minutes is worth at an hourly rate, rounded half up."""
    return (minutes * rate_cents + 30) // 60


def floor_topup(database: Database, *, start: date, end: date) -> FloorTopupReport:
    """Which weeks fell under the floor and what the shortfall is worth."""
    rows = []
    week_start = start - timedelta(days=start.weekday())
    while week_start <= end:
        report = contract_week.contract_week(database, week_start=week_start)
        for row in report.rows:
            if row.met:
                continue
            funder = parties.require_funder(database, row.funder_reference)
            rate_cents = rate_store.rate_on(
                database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                week_start,
                fallback_cents=funder.hourly_rate_cents,
            )
            rows.append(
                FloorWeek(
                    funder_reference=row.funder_reference,
                    week_start=week_start,
                    shortfall_minutes=row.shortfall_minutes,
                    rate_cents=rate_cents,
                    value_cents=price_minutes(row.shortfall_minutes, rate_cents),
                )
            )
        week_start += timedelta(days=7)
    rows.sort(key=lambda row: (-row.value_cents, row.week_start, row.funder_reference))
    return FloorTopupReport(start=start, end=end, rows=tuple(rows))
