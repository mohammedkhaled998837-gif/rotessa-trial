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

from rotessa.errors import InputError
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


def dispute_settlement(database: Database, *, start: date, end: date) -> DisputeSettlement:
    """How long each month's cleared queries had been held."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    cleared: Sequence[InvoiceDispute] = dispute_store.settled_between(
        database, start=start, end=end
    )

    months: list[SettlementMonth] = []
    for month in _span(start, end):
        in_month: list[InvoiceDispute] = []
        waits: list[int] = []
        for dispute in cleared:
            resolved = dispute.resolved_on
            if resolved is not None and _month_start(resolved) == month:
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
