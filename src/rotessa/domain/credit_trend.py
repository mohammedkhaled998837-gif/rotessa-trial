"""What the agency gave back, month by month.

The credits report lists the claims reduced in a period and why. The month is the unit a
contract review reads: a funder whose credits climb every month is a funder whose claims are
being rejected on the same point over and over, and that is a billing process to fix rather
than a one-off argument.

A credit is counted in the month it was issued, which is when the money was given up. The
share is of the month's billing, so a quiet month with a small credit does not read as a
catastrophe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import credits as credit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CreditMonth:
    """One month's credit notes against the billing they came out of."""

    month_start: date
    notes: int
    credited_cents: int
    billed_cents: int

    @property
    def share_bp(self) -> int:
        """The credits as a share of the month's billing, in basis points."""
        if self.billed_cents == 0:
            return 0
        return round(self.credited_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class CreditTrend:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[CreditMonth, ...]

    @property
    def credited_cents(self) -> int:
        return sum(month.credited_cents for month in self.months)

    @property
    def notes(self) -> int:
        return sum(month.notes for month in self.months)


def _billed_by_month(database: Database, *, start: date, end: date) -> dict[date, int]:
    """What was billed on the invoices issued in each month of a window."""
    billed: dict[date, int] = {}
    for month, _funder, amount in billing_store.billed_by_funder_month(
        database, start=start, end=end, before_credits=True
    ):
        year, number = month.split("-")
        key = date(int(year), int(number), 1)
        billed[key] = billed.get(key, 0) + amount
    return billed


def credit_trend(database: Database, *, start: date, end: date) -> CreditTrend:
    """The credits issued in the window, month by month, against that month's billing."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    notes: dict[date, list[int]] = {}
    for note in credit_store.between(database, start=start, end=end):
        entry = notes.setdefault(note.issued_on.replace(day=1), [0, 0])
        entry[0] += 1
        entry[1] += note.amount_cents
    billed_cents = _billed_by_month(database, start=start, end=end)
    months: dict[date, list[int]] = {}
    first = start.replace(day=1)
    while first <= end:
        entry = notes.get(first, [0, 0])
        months[first] = [entry[0], entry[1], billed_cents.get(first, 0)]
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    return CreditTrend(
        months=tuple(
            CreditMonth(
                month_start=key,
                notes=value[0],
                credited_cents=value[1],
                billed_cents=value[2],
            )
            for key, value in sorted(months.items())
        )
    )
