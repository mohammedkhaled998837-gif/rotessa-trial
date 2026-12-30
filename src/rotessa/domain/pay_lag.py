"""How long a carer waits to be paid for a period.

The payroll report lists the runs nobody has paid yet, which is the work waiting. It cannot
say whether the agency pays in a week or in a month, and that is the number carers talk
about: a rota that is paid late loses its bank staff first, and nobody writes it down
anywhere.

The lag is the days between the end of the period a pay run covers and the day the money
left the account. A run that has not been paid has no lag yet, so it is counted as unpaid
rather than as a zero, which would make the average look better than it is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PayLagMonth:
    """One month's pay runs, how many were paid and how long they took."""

    month_start: date
    runs: int
    paid: int
    days_total: int

    @property
    def unpaid(self) -> int:
        return self.runs - self.paid

    @property
    def average_days(self) -> int:
        """The days a paid run took, on average, in whole days."""
        if self.paid == 0:
            return 0
        return self.days_total // self.paid


@dataclass(frozen=True, slots=True)
class PayLag:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[PayLagMonth, ...]

    @property
    def runs(self) -> int:
        return sum(month.runs for month in self.months)

    @property
    def unpaid(self) -> int:
        return sum(month.unpaid for month in self.months)

    @property
    def average_days(self) -> int:
        paid = sum(month.paid for month in self.months)
        if paid == 0:
            return 0
        return sum(month.days_total for month in self.months) // paid


def pay_lag(database: Database, *, start: date, end: date) -> PayLag:
    """The days between a period ending and the pay run leaving the account."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    months: list[PayLagMonth] = []
    counted: dict[date, list[int]] = {}
    for line in pay_line_store.pay_movements(database, start=start, end=end, include_payments=True):
        entry = counted.setdefault(line.day_on.replace(day=1), [0, 0, 0])
        if line.kind == "run":
            entry[0] += 1
        elif line.kind == "payment":
            entry[1] += 1
            entry[2] += (line.day_on - line.period_end).days
    first = start.replace(day=1)
    while first <= end:
        runs, paid, days = counted.get(first, [0, 0, 0])
        months.append(PayLagMonth(month_start=first, runs=runs, paid=paid, days_total=days))
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return PayLag(months=tuple(months))
