"""The pay lines that pay money for no visits at all.

A pay line is what a carer is paid for the visits they delivered. One that carries money and zero
visits is a payment nothing supports: a hand adjustment, a duplicated period, or a rate applied to a
run that was never worked. It is small money and easy to miss, and it is the kind of line a payroll
audit finds a year later.

A line counts when its period starts in the window, it is live, it pays for no visits and it carries
money.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import coerce
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PayLineWithoutVisits:
    """One live pay line paying for nothing."""

    pay_line_id: str
    carer_reference: str
    period_start: date
    period_end: date
    amount_cents: int


@dataclass(frozen=True, slots=True)
class PayLineNoVisits:
    """Every such line, the earliest period first."""

    rows: tuple[PayLineWithoutVisits, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def pay_line_no_visits(database: Database, *, start: date, end: date) -> PayLineNoVisits:
    """Which live pay lines in the window pay money for no visits."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        PayLineWithoutVisits(
            pay_line_id=str(row["pay_line_id"]),
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            period_start=coerce.day(str(row["period_start"]), column="pay_lines.period_start"),
            period_end=coerce.day(str(row["period_end"]), column="pay_lines.period_end"),
            amount_cents=int(str(row["amount"])),
        )
        for row in pay_line_store.paid_without_visits(database, start=start, end=end)
    ]
    return PayLineNoVisits(rows=tuple(rows))
