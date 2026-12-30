"""What an hour of delivered care cost in pay, month by month.

The pay rate trend divides the pay runs by the minutes they paid for, which is the rate the
agency agreed. This divides the same pay by the care that actually reached a client, and the
difference between the two is the paid time nobody was with anybody: travel, waiting and the
gaps between visits.

The pay is the runs whose period starts in the month and the care is the visits delivered in
it, which are the dates the records carry. A month with no delivered care has no hour to give
and shows a dash rather than a zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DeliveredHourMonth:
    """One month's pay against the care that reached a client."""

    month_start: date
    pay_cents: int
    delivered_minutes: int

    @property
    def cost_per_hour_cents(self) -> int | None:
        """What an hour of delivered care cost in pay, or none if nothing was delivered."""
        if self.delivered_minutes == 0:
            return None
        return (self.pay_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class PayPerDeliveredHour:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[DeliveredHourMonth, ...]

    @property
    def pay_cents(self) -> int:
        return sum(month.pay_cents for month in self.months)

    @property
    def delivered_minutes(self) -> int:
        return sum(month.delivered_minutes for month in self.months)

    @property
    def cost_per_hour_cents(self) -> int:
        if self.delivered_minutes == 0:
            return 0
        return (self.pay_cents * 60) // self.delivered_minutes


def pay_per_delivered_hour(database: Database, *, start: date, end: date) -> PayPerDeliveredHour:
    """The pay of each month against the care delivered in it."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    pay: dict[date, int] = {}
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        month = line.period_start.replace(day=1)
        pay[month] = pay.get(month, 0) + line.amount_cents
    delivered: dict[date, int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        month = visit.visit_date.replace(day=1)
        delivered[month] = delivered.get(month, 0) + (visit.minutes_delivered or 0)
    months: list[DeliveredHourMonth] = []
    first = start.replace(day=1)
    while first <= end:
        months.append(
            DeliveredHourMonth(
                month_start=first,
                pay_cents=pay.get(first, 0),
                delivered_minutes=delivered.get(first, 0),
            )
        )
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return PayPerDeliveredHour(months=tuple(months))
