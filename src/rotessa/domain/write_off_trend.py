"""What was given up on, month by month.

The write-offs report lists the balances a period gave up on and why. A list is read once and
forgotten; the month-by-month figure is what shows whether giving up is a habit that is growing or a
bad quarter that has passed.

The month is the month the balance was written off, which is the day the decision was taken rather
than the day the invoice was issued.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffMonth:
    """One month's written-off balances."""

    month_start: date
    balances: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class WriteOffTrend:
    """Every month with a write-off in it, earliest first."""

    rows: tuple[WriteOffMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def balances(self) -> int:
        return sum(row.balances for row in self.rows)


def write_off_trend(database: Database, *, start: date, end: date) -> WriteOffTrend:
    """What was written off in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[date, list[int]] = {}
    for write_off in write_off_store.between(database, start=start, end=end):
        month = write_off.written_off_on.replace(day=1)
        running = counted.setdefault(month, [0, 0])
        running[0] += 1
        running[1] += write_off.amount_cents
    rows = [
        WriteOffMonth(month_start=month, balances=balances, amount_cents=amount)
        for month, (balances, amount) in counted.items()
    ]
    return WriteOffTrend(rows=tuple(sorted(rows, key=lambda row: row.month_start)))
