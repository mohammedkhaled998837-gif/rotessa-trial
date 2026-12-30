"""How long a carer waited to be paid, month by month.

The unpaid pay report shows what is still owed and the pay run trend shows how much was run.
Neither says how long the wait was: a month that paid on the third day and a month that paid on the
twentieth both read as paid, and only one of them is a carer looking for another job.

The wait is counted from the end of the period the money was for to the day it left the account,
so a fortnightly period paid a week late shows as seven days rather than as nothing. A line with no
payment date has no wait to measure and is counted as still owed instead.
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
class PayLagMonth:
    """One month of pay periods and how long their money took to arrive."""

    month_start: date
    lines: int
    paid: int
    wait_days: int
    longest_wait: int
    unpaid: int
    unpaid_cents: int

    @property
    def average_wait(self) -> float | None:
        """How long the month's paid money took, on average, in days."""
        if self.paid == 0:
            return None
        return self.wait_days / self.paid


@dataclass(frozen=True, slots=True)
class PayLagTrend:
    """The months of the window."""

    months: tuple[PayLagMonth, ...]

    @property
    def unpaid_cents(self) -> int:
        return sum(month.unpaid_cents for month in self.months)

    @property
    def longest_wait(self) -> int:
        return max((month.longest_wait for month in self.months), default=0)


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


def pay_lag_trend(database: Database, *, start: date, end: date) -> PayLagTrend:
    """How long each month's carers waited for their money."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    lines: Sequence[PayLine] = pay_line_store.pay_lines_in(database, start=start, end=end)

    months: list[PayLagMonth] = []
    for month in _span(start, end):
        in_month = [line for line in lines if _month_start(line.period_end) == month]
        paid = [line for line in in_month if line.paid_on is not None]
        waits = [(line.paid_on - line.period_end).days for line in paid if line.paid_on]
        months.append(
            PayLagMonth(
                month_start=month,
                lines=len(in_month),
                paid=len(paid),
                wait_days=sum(waits),
                longest_wait=max(waits, default=0),
                unpaid=len(in_month) - len(paid),
                unpaid_cents=sum(line.amount_cents for line in in_month if line.paid_on is None),
            )
        )
    return PayLagTrend(months=tuple(months))
