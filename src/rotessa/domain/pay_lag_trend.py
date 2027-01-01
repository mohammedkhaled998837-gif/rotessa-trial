"""How long a carer waited to be paid, month by month.

The unpaid pay report shows what is still owed and the pay run trend shows how much was run.
Neither says how long the wait was: a month that paid on the third day and a month that paid on the
twentieth both read as paid, and only one of them is a carer looking for another job.

The wait is counted from the end of the period the money was for to the day it left the account,
so a fortnightly period paid a week late shows as seven days rather than as nothing. A line with no
payment date has no wait to measure and is counted as still owed instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, month_start, month_starts
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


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


def pay_lag_trend(database: Database, *, start: date, end: date) -> PayLagTrend:
    """How long each month's carers waited for their money."""
    check_window(start, end)
    lines = pay_line_store.pay_movements(database, start=start, end=end, include_payments=True)

    months: list[PayLagMonth] = []
    for month in month_starts(start, end):
        in_month = [line for line in lines if month_start(line.day_on) == month]
        paid = [line for line in in_month if line.kind == "payment"]
        waits = [(line.day_on - line.period_end).days for line in paid]
        runs = sum(line.kind == "run" for line in in_month)
        voids = sum(line.kind == "void" for line in in_month)
        months.append(
            PayLagMonth(
                month_start=month,
                lines=runs,
                paid=len(paid),
                wait_days=sum(waits),
                longest_wait=max(waits, default=0),
                unpaid=runs - voids - len(paid),
                unpaid_cents=sum(line.amount_cents for line in in_month),
            )
        )
    return PayLagTrend(months=tuple(months))
