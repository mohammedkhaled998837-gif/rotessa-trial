"""What the agency paid carers an hour, month by month, and how much of it has left the account.

The pay run trend shows how much the agency ran by month. It does not show the hour behind that
money: a month whose paid hour fell because a rate was not carried over, or because a stretch was
paid at an old figure, is a real loss to the carer and a real risk to the agency, invisible in a

The hour is the pay lines' own money over their own minutes, split by whether the money has left the
account, so an unpaid stretch does not hide behind a paid one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database
from rotessa.store.records import PayLine


@dataclass(frozen=True, slots=True)
class PayHourMonth:
    """One month of pay lines, paid and unpaid read apart."""

    month_start: date
    minutes: int
    paid_minutes: int
    amount_cents: int
    paid_cents: int

    @property
    def rate_cents(self) -> int | None:
        """What the month's paid hour came to, or None when nothing was paid."""
        if self.paid_minutes <= 0:
            return None
        return (self.paid_cents * 60) // self.paid_minutes

    @property
    def unpaid_cents(self) -> int:
        return self.amount_cents - self.paid_cents

    @property
    def unpaid_minutes(self) -> int:
        return self.minutes - self.paid_minutes


@dataclass(frozen=True, slots=True)
class PayHourTrend:
    """The months of the window."""

    months: tuple[PayHourMonth, ...]

    @property
    def unpaid_cents(self) -> int:
        return sum(month.unpaid_cents for month in self.months)

    @property
    def paid_cents(self) -> int:
        return sum(month.paid_cents for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def pay_hour_trend(database: Database, *, start: date, end: date) -> PayHourTrend:
    """What the agency paid an hour in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lines: Sequence[PayLine] = pay_line_store.pay_lines_in(database, start=start, end=end)

    months: list[PayHourMonth] = []
    for month in _span(start, end):
        in_month = [line for line in lines if _month_start(line.period_start) == month]
        paid = [line for line in in_month if line.paid_on is not None]
        months.append(
            PayHourMonth(
                month_start=month,
                minutes=sum(line.minutes for line in in_month),
                paid_minutes=sum(line.minutes for line in paid),
                amount_cents=sum(line.amount_cents for line in in_month),
                paid_cents=sum(line.amount_cents for line in paid),
            )
        )
    return PayHourTrend(months=tuple(months))
