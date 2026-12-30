"""What the funders' agreed schedules put down for each month.

The instalment list shows the parts of one invoice's schedule and the arrears report shows what is
late. Neither shows the month the schedules land in: a month with six instalments due on one day is
a month the bank has to cover, and a schedule spread over a quarter is the same money with room.

An instalment is read against the month it falls due in, and the invoices figure is how many
schedules touch the month, so a month with many small parts is not read as a bigger month.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database
from rotessa.store.records import Instalment


@dataclass(frozen=True, slots=True)
class InstalmentMonth:
    """One month of agreed schedule parts."""

    month_start: date
    instalments: int
    invoices: int
    amount_cents: int

    @property
    def average_cents(self) -> int | None:
        """What a part came to on average, or None for a quiet month."""
        if self.instalments == 0:
            return None
        return self.amount_cents // self.instalments


@dataclass(frozen=True, slots=True)
class InstalmentDue:
    """The months of the window."""

    months: tuple[InstalmentMonth, ...]

    @property
    def amount_cents(self) -> int:
        return sum(month.amount_cents for month in self.months)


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


def instalment_due(database: Database, *, start: date, end: date) -> InstalmentDue:
    """What the schedules put down for each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    parts: Sequence[Instalment] = instalment_store.due_between(database, start=start, end=end)

    months: list[InstalmentMonth] = []
    for month in _span(start, end):
        in_month = [part for part in parts if _month_start(part.due_on) == month]
        months.append(
            InstalmentMonth(
                month_start=month,
                instalments=len(in_month),
                invoices=len({part.invoice_id for part in in_month}),
                amount_cents=sum(part.amount_cents for part in in_month),
            )
        )
    return InstalmentDue(months=tuple(months))
