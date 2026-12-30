"""What an hour of care costs to deliver, month by month.

A margin says what is left once the carers are paid and a pay report says what the pay
runs came to; neither answers the question an agency asks when it negotiates a rate,
which is what an hour of care actually costs to deliver and whether that is rising. The
figure is pay over delivered minutes, so it is a cost per hour of care rather than per
hour paid: a rota with travel and gaps between visits costs more per delivered hour than
per paid one, and that difference is the thing worth watching.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnitCostMonth:
    """One month's pay, the minutes of care it delivered, and what an hour came to."""

    month_start: date
    cost_cents: int
    delivered_minutes: int

    @property
    def cost_per_hour_cents(self) -> int:
        """What an hour of delivered care cost, in whole cents, with no float involved."""
        if self.delivered_minutes <= 0:
            return 0
        return (self.cost_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class UnitCost:
    """A window's pay and delivered minutes, and what an hour of care came to."""

    cost_cents: int
    delivered_minutes: int

    @property
    def cost_per_hour_cents(self) -> int:
        if self.delivered_minutes <= 0:
            return 0
        return (self.cost_cents * 60) // self.delivered_minutes


def _check_window(start: date, end: date) -> None:
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _next_month(day: date) -> date:
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def _minutes_delivered(database: Database, *, start: date, end: date) -> dict[date, int]:
    """The minutes of care actually delivered, by the month of the visit."""
    delivered: dict[date, int] = {}
    for visit in visit_store.completed_between(database, start=start, end=end):
        minutes = (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else visit.duration_minutes
        )
        month = _month_start(visit.visit_date)
        delivered[month] = delivered.get(month, 0) + minutes
    return delivered


def _pay(database: Database, *, start: date, end: date) -> dict[date, int]:
    """What the pay runs cost, by the month of the period they cover."""
    cost: dict[date, int] = {}
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        month = _month_start(line.period_start)
        cost[month] = cost.get(month, 0) + line.amount_cents
    return cost


def unit_cost(database: Database, *, start: date, end: date) -> UnitCost:
    """The window's pay over the care it delivered, as one figure."""
    _check_window(start, end)
    cost = _pay(database, start=start, end=end)
    delivered = _minutes_delivered(database, start=start, end=end)
    return UnitCost(
        cost_cents=sum(cost.values()),
        delivered_minutes=sum(delivered.values()),
    )


def unit_cost_by_month(database: Database, *, start: date, end: date) -> list[UnitCostMonth]:
    """Every month in the window, with both sides of the figure beside each other.

    A month with pay but no delivered care is kept, because that is a month the agency
    paid for care it did not deliver, and a month that disappears from the trend is the
    one somebody has to explain.
    """
    _check_window(start, end)
    cost = _pay(database, start=start, end=end)
    delivered = _minutes_delivered(database, start=start, end=end)
    months: list[UnitCostMonth] = []
    first = _month_start(start)
    while first <= end:
        months.append(
            UnitCostMonth(
                month_start=first,
                cost_cents=cost.get(first, 0),
                delivered_minutes=delivered.get(first, 0),
            )
        )
        first = _next_month(first)
    return months
