"""What the agency paid carers an hour, month by month, and how much of it has left the account.

The pay run trend shows how much the agency ran by month. It does not show the hour behind that
money: a month whose paid hour fell because a rate was not carried over, or because a stretch was
paid at an old figure, is a real loss to the carer and a real risk to the agency, invisible in a

The hour is the pay lines' own money over their own minutes, split by whether the money has left the
account, so an unpaid stretch does not hide behind a paid one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, month_start, month_starts
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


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


def pay_hour_trend(database: Database, *, start: date, end: date) -> PayHourTrend:
    """What the agency paid an hour in each month of the window."""
    check_window(start, end)
    lines = pay_line_store.pay_movements(database, start=start, end=end, include_payments=True)

    months: list[PayHourMonth] = []
    for month in month_starts(start, end):
        entries = [line for line in lines if month_start(line.day_on) == month]
        in_month = [line for line in entries if line.kind != "payment"]
        paid = [line for line in entries if line.kind == "payment"]
        months.append(
            PayHourMonth(
                month_start=month,
                minutes=sum(line.minutes for line in in_month),
                paid_minutes=-sum(line.minutes for line in paid),
                amount_cents=sum(line.amount_cents for line in in_month),
                paid_cents=-sum(line.amount_cents for line in paid),
            )
        )
    return PayHourTrend(months=tuple(months))
