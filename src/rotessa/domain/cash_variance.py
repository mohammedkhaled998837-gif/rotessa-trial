"""What arrived in a month against what was still owed on that month's invoices.

The expected cash report says what the invoices due in a month still owe and the cash report
says what came through the door. Read apart, a month that collected a little against a large
backlog looks like a good month, and a month that collected a lot against nothing owed looks
like a crisis. Subtracting them is what makes the two comparable.

The two sides are read from their own dates, which is the honest reading: the money that
arrived in a month is not the money owed on that month's invoices. The gap is positive when
more came in than the month's invoices still owe, which is what a month that cleared a
backlog looks like. A month with nothing on either side keeps its row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.errors import InputError
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VarianceMonth:
    """One month's receipts against what that month's invoices still owe."""

    month_start: date
    still_due_cents: int
    received_cents: int

    @property
    def gap_cents(self) -> int:
        """Received less still owed: positive is a month that cleared a backlog."""
        return self.received_cents - self.still_due_cents

    @property
    def gap_bp(self) -> int:
        """The gap as a share of what was still owed, in basis points."""
        if self.still_due_cents == 0:
            return 0
        return round(self.gap_cents * 10_000 / self.still_due_cents)


@dataclass(frozen=True, slots=True)
class CashVariance:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[VarianceMonth, ...]

    @property
    def still_due_cents(self) -> int:
        return sum(month.still_due_cents for month in self.months)

    @property
    def received_cents(self) -> int:
        return sum(month.received_cents for month in self.months)

    @property
    def gap_cents(self) -> int:
        return self.received_cents - self.still_due_cents


def cash_variance(database: Database, *, start: date, end: date) -> CashVariance:
    """Receipts against what was still owed, month by month."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    still_due = {
        row.month_start: row.amount_cents
        for row in money_views.expected_by_month(database, start=start, end=end)
    }
    received = {
        row.month_start: row.received_cents
        for row in money_views.cash_by_month(database, start=start, end=end)
    }
    months: list[VarianceMonth] = []
    first = start.replace(day=1)
    while first <= end:
        months.append(
            VarianceMonth(
                month_start=first,
                still_due_cents=still_due.get(first, 0),
                received_cents=received.get(first, 0),
            )
        )
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return CashVariance(months=tuple(months))
