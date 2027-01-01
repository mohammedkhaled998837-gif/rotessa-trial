"""How long funders held money in queries, and what each month settled.

The dispute exposure report says what is held today and the dispute list says what is open.
Neither says how the held money ends: a query answered in nine days is a funder doing its job, and
one held for four months is money the agency earned and could not spend.

A dispute is read against the month it was resolved in, and the wait is counted from the day it
was opened, so a month that cleared old queries shows the long waits rather than hiding them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, month_start, month_starts
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database
from rotessa.store.records import InvoiceDispute


@dataclass(frozen=True, slots=True)
class SettlementMonth:
    """One month of queries cleared."""

    month_start: date
    settled: int
    amount_cents: int
    wait_days: int
    longest_wait: int

    @property
    def average_wait(self) -> float | None:
        """How long the month's cleared queries had been held, on average."""
        if self.settled == 0:
            return None
        return self.wait_days / self.settled


@dataclass(frozen=True, slots=True)
class DisputeSettlement:
    """The months of the window."""

    months: tuple[SettlementMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(month.amount_cents for month in self.months)

    @property
    def longest_wait(self) -> int:
        return max((month.longest_wait for month in self.months), default=0)


def dispute_settlement(database: Database, *, start: date, end: date) -> DisputeSettlement:
    """How long each month's cleared queries had been held."""
    check_window(start, end)
    cleared: Sequence[InvoiceDispute] = dispute_store.settled_between(
        database, start=start, end=end
    )

    months: list[SettlementMonth] = []
    for month in month_starts(start, end):
        in_month: list[InvoiceDispute] = []
        waits: list[int] = []
        for dispute in cleared:
            resolved = dispute.resolved_on
            if resolved is not None and month_start(resolved) == month:
                in_month.append(dispute)
                waits.append((resolved - dispute.opened_on).days)
        months.append(
            SettlementMonth(
                month_start=month,
                settled=len(in_month),
                amount_cents=sum(dispute.amount_cents for dispute in in_month),
                wait_days=sum(waits),
                longest_wait=max(waits, default=0),
            )
        )
    return DisputeSettlement(months=tuple(months))
