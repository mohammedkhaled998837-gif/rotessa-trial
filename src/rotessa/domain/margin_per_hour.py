"""What an hour of care leaves after the pay, month by month.

The margin report gives a month's revenue, its pay and the difference. A margin on a month is
hard to read on its own: a month that delivered twice the care with the same percentage
margin is a month that earned twice as much, and a percentage hides that. The hour is the
unit that does not.

The revenue and the pay are the margin report's own figures, read from the same months; the
hours are the care delivered in those months, so the three are read against each other rather
than against a different denominator.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_figures
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class HourMonth:
    """One month's revenue, pay, delivered hours and what an hour left."""

    month_start: date
    revenue_cents: int
    cost_cents: int
    delivered_minutes: int

    @property
    def margin_cents(self) -> int:
        return self.revenue_cents - self.cost_cents

    @property
    def margin_per_hour_cents(self) -> int:
        """What an hour of delivered care left after its pay."""
        if self.delivered_minutes <= 0:
            return 0
        return (self.margin_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class MarginPerHour:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[HourMonth, ...]

    @property
    def margin_cents(self) -> int:
        return sum(month.margin_cents for month in self.months)

    @property
    def delivered_minutes(self) -> int:
        return sum(month.delivered_minutes for month in self.months)

    @property
    def margin_per_hour_cents(self) -> int:
        if self.delivered_minutes <= 0:
            return 0
        return (self.margin_cents * 60) // self.delivered_minutes


def margin_per_hour(database: Database, *, start: date, end: date) -> MarginPerHour:
    """The margin an hour of care left, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    delivered: dict[date, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        month = visit.visit_date.replace(day=1)
        delivered[month] = delivered.get(month, 0) + (visit.minutes_delivered or 0)
    months: list[HourMonth] = []
    for margin in money_figures.margin_by_month(database, start=start, end=end):
        months.append(
            HourMonth(
                month_start=margin.month_start,
                revenue_cents=margin.revenue_cents,
                cost_cents=margin.cost_cents,
                delivered_minutes=delivered.get(margin.month_start, 0),
            )
        )
    return MarginPerHour(months=tuple(months))
