"""How much of the money that came in went straight back out.

The refunds report lists what was sent back and the cash report nets it off the receipts. A
month that took twenty thousand and refunded four of them looks like a month that collected
twenty, and the four thousand is the number that says the billing was wrong in the first place.

The refunds are read in the month they were issued and the receipts in the month they arrived,
which are the dates the records carry. A month with no receipts keeps its row and shows a dash
rather than a share, because a month nobody paid is not a month with nothing refunded.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.domain.timeframe import check_window, month_starts
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundMonth:
    """One month's refunds against the money that arrived."""

    month_start: date
    refunds: int
    refunded_cents: int
    received_cents: int

    @property
    def share_bp(self) -> int | None:
        """The refunds as a share of the month's receipts, or none if nothing arrived."""
        if self.received_cents == 0:
            return None
        return round(self.refunded_cents * 10_000 / self.received_cents)


@dataclass(frozen=True, slots=True)
class RefundShare:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[RefundMonth, ...]

    @property
    def refunded_cents(self) -> int:
        return sum(month.refunded_cents for month in self.months)

    @property
    def received_cents(self) -> int:
        return sum(month.received_cents for month in self.months)


def refund_share(database: Database, *, start: date, end: date) -> RefundShare:
    """The money sent back, month by month, against what arrived."""
    check_window(start, end)
    refunded = {
        row.month_start: (row.lines, row.amount_cents)
        for row in money_views.refunds_by_month(database, start=start, end=end)
    }
    received = {
        row.month_start: row.received_cents
        for row in money_views.cash_by_month(database, start=start, end=end)
    }
    months: list[RefundMonth] = []
    for first in month_starts(start, end):
        count, amount = refunded.get(first, (0, 0))
        months.append(
            RefundMonth(
                month_start=first,
                refunds=count,
                refunded_cents=amount,
                received_cents=received.get(first, 0),
            )
        )
    return RefundShare(months=tuple(months))
