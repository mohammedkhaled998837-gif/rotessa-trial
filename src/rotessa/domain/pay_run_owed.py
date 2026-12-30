"""Which pay periods nobody has paid yet, and how long each has been waiting.

The unpaid pay report counts the periods and the pay lag trend says how long paid ones took. Neither
shows the shape: four periods waiting two days each is a normal week, one waiting two months is
money a carer asks about, and both read as a count.

A period is read from its own end date to the day the report is run, and only counted once it has
ended, so the period still being worked is not counted as owed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OwedPeriod:
    """One pay period nobody has paid."""

    period_start: date
    period_end: date
    carers: int
    minutes: int
    owed_cents: int
    waiting_days: int


@dataclass(frozen=True, slots=True)
class PayRunOwed:
    """Every unpaid period, the oldest first."""

    as_of: date
    rows: tuple[OwedPeriod, ...]

    @property
    def owed_cents(self) -> int:
        return sum(row.owed_cents for row in self.rows)

    @property
    def periods(self) -> int:
        return len(self.rows)

    @property
    def longest_wait(self) -> int:
        return max((row.waiting_days for row in self.rows), default=0)


def pay_run_owed(database: Database, *, as_of: date) -> PayRunOwed:
    """Which pay periods are unpaid as of a day."""
    lines = pay_line_store.unpaid_pay_lines(database, as_of=as_of)

    grouped: dict[tuple[date, date], list[tuple[str, int, int]]] = {}
    for line in lines:
        grouped.setdefault((line.period_start, line.period_end), []).append(
            (line.carer_id, line.minutes, line.amount_cents)
        )

    rows = [
        OwedPeriod(
            period_start=start,
            period_end=end,
            carers=len({carer for carer, _, _ in entries}),
            minutes=sum(minutes for _, minutes, _ in entries),
            owed_cents=sum(amount for _, _, amount in entries),
            waiting_days=(as_of - end).days,
        )
        for (start, end), entries in grouped.items()
    ]
    rows.sort(key=lambda row: (row.period_end, row.period_start))
    return PayRunOwed(as_of=as_of, rows=tuple(rows))
