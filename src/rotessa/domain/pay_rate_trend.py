"""What an hour of care cost in pay, month by month.

The unit cost report divides a window's pay by the care it delivered, which is one figure for
a period. The month is the number a board reads, and a rate that drifts up two percent a
month is the cost of a pay rise or a rota that keeps sending bank carers, long before it
shows in a margin.

The rate is the pay run's own money over the minutes it paid for, so it is what the agency
paid for an hour of care rather than what it charged. The two sides come from the same lines,
which is why a month with no pay has no rate at all rather than a perfect one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RateMonth:
    """One month's pay, the minutes it paid for and what an hour came to."""

    month_start: date
    lines: int
    minutes: int
    amount_cents: int

    @property
    def rate_cents(self) -> int:
        """What an hour of paid care cost in the month."""
        if self.minutes <= 0:
            return 0
        return (self.amount_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class PayRateTrend:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[RateMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(month.amount_cents for month in self.months)

    @property
    def minutes(self) -> int:
        return sum(month.minutes for month in self.months)

    @property
    def rate_cents(self) -> int:
        """The window's pay over the minutes it paid for, as one figure."""
        if self.minutes <= 0:
            return 0
        return (self.amount_cents * 60) // self.minutes


def pay_rate_trend(database: Database, *, start: date, end: date) -> PayRateTrend:
    """The pay rate month by month, including dated withdrawals."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[date, list[int]] = {}
    for line in pay_line_store.pay_movements(database, start=start, end=end):
        entry = counted.setdefault(line.day_on.replace(day=1), [0, 0, 0])
        entry[0] += int(line.kind == "run")
        entry[1] += line.minutes
        entry[2] += line.amount_cents
    months: list[RateMonth] = []
    first = start.replace(day=1)
    while first <= end:
        lines, minutes, amount = counted.get(first, [0, 0, 0])
        months.append(
            RateMonth(
                month_start=first,
                lines=lines,
                minutes=minutes,
                amount_cents=amount,
            )
        )
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return PayRateTrend(months=tuple(months))
