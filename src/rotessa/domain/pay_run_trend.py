"""How much pay the agency ran each month, and how many carers it went to.

The pay mix says how a month's wage bill splits between employed and bank staff and the pay rate
trend says what an hour cost. Neither says how big the run itself was: a month that paid the same
money to twice as many carers is a month with twice the admin and half the hours each.

The first run accrues at the start of the pay period. Later withdrawals and
replacement runs change costs in the month they are posted.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RunMonth:
    """One month's pay runs."""

    month_start: date
    runs: int
    carers: int
    minutes: int
    amount_cents: int
    voided_cents: int = 0

    @property
    def average_cents(self) -> int:
        """What the average run in the month came to."""
        if self.runs <= 0:
            return 0
        return round(self.amount_cents / self.runs)


@dataclass(frozen=True, slots=True)
class PayRunTrend:
    """Every month with a pay run in it, earliest first."""

    rows: tuple[RunMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def runs(self) -> int:
        return sum(row.runs for row in self.rows)


def pay_run_trend(database: Database, *, start: date, end: date) -> PayRunTrend:
    """How many pay runs each month held and what they came to."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[date, list[int]] = {}
    carers: dict[date, set[str]] = {}
    for line in pay_line_store.pay_movements(database, start=start, end=end):
        month = line.day_on.replace(day=1)
        running = counted.setdefault(month, [0, 0, 0, 0])
        running[0] += int(line.kind == "run")
        running[1] += line.minutes
        running[2] += line.amount_cents
        if line.kind == "void":
            running[3] -= line.amount_cents
        carers.setdefault(month, set()).add(line.carer_id)
    rows = [
        RunMonth(
            month_start=month,
            runs=runs,
            carers=len(carers[month]),
            minutes=minutes,
            amount_cents=amount,
            voided_cents=voided,
        )
        for month, (runs, minutes, amount, voided) in counted.items()
    ]
    return PayRunTrend(rows=tuple(sorted(rows, key=lambda row: row.month_start)))
