"""What was taken back off pay runs, and why, month by month.

The pay variance report says how the pay run moved and the pay run owed report says what is unpaid.
Neither shows the money withdrawn: a period voided and re-run is a correction, one voided with no
re-run is a carer who lost a week, and the two read the same in a total.

A withdrawn line is read against the month it was withdrawn in, and the reasons are counted so a
month of corrections can be told from a month of mistakes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo

from rotessa.clock import UTC
from rotessa.domain.timeframe import check_window, month_start, month_starts
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VoidMonth:
    """One month of withdrawn pay lines."""

    month_start: date
    lines: int
    minutes: int
    amount_cents: int
    reasons: tuple[tuple[str, int], ...]

    @property
    def hours(self) -> float:
        return self.minutes / 60


@dataclass(frozen=True, slots=True)
class PayVoids:
    """The months of the window."""

    months: tuple[VoidMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(month.amount_cents for month in self.months)

    @property
    def lines(self) -> int:
        return sum(month.lines for month in self.months)


def pay_voids(database: Database, *, start: date, end: date, zone: tzinfo = UTC) -> PayVoids:
    """What was withdrawn from pay runs in each month of the window."""
    check_window(start, end)
    rows = pay_line_store.voided_between(database, start=start, end=end, zone=zone)

    months: list[VoidMonth] = []
    for month in month_starts(start, end):
        in_month = [row for row in rows if month_start(row[0]) == month]
        counts: dict[str, int] = {}
        for row in in_month:
            key = row[4] or "no reason given"
            counts[key] = counts.get(key, 0) + 1
        months.append(
            VoidMonth(
                month_start=month,
                lines=len(in_month),
                minutes=sum(row[2] for row in in_month),
                amount_cents=sum(row[3] for row in in_month),
                reasons=tuple(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))),
            )
        )
    return PayVoids(months=tuple(months))
