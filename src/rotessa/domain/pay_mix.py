"""How much of the pay run goes to employed staff and how much to bank.

An agency that leans on bank carers pays more an hour and cannot promise continuity, and
one that leans on employed staff carries the cost of the hours nobody books. Neither is
wrong; the mix is a choice, and it moves month to month without anybody deciding it. The
pay reports give the total and the cost reports give the rate, and neither shows the split.

Months are read by the month a pay period starts in, which is the month the run belongs to
in every other money report. A month with no pay keeps its row, and both sides of the split
are always shown: a month with nothing but bank staff is the month to look at.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PayMixMonth:
    """One month's pay, split between employed staff and bank."""

    month_start: date
    employed_cents: int
    bank_cents: int
    employed_minutes: int
    bank_minutes: int

    @property
    def total_cents(self) -> int:
        return self.employed_cents + self.bank_cents

    @property
    def bank_share_bp(self) -> int:
        """The share of the month's pay that went to bank carers, in basis points."""
        if self.total_cents == 0:
            return 0
        return round(self.bank_cents * 10_000 / self.total_cents)


@dataclass(frozen=True, slots=True)
class PayMix:
    """Every month in the window, earliest first, with the empty months kept."""

    months: tuple[PayMixMonth, ...]

    @property
    def employed_cents(self) -> int:
        return sum(month.employed_cents for month in self.months)

    @property
    def bank_cents(self) -> int:
        return sum(month.bank_cents for month in self.months)

    @property
    def bank_share_bp(self) -> int:
        total = self.employed_cents + self.bank_cents
        if total == 0:
            return 0
        return round(self.bank_cents * 10_000 / total)


def pay_mix(database: Database, *, start: date, end: date) -> PayMix:
    """The window's pay, month by month, split by the carer's employment type."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    months: dict[date, list[int]] = {}
    for day in (start, end):
        months.setdefault(day.replace(day=1), [0, 0, 0, 0])
    first = start.replace(day=1)
    while first <= end:
        months.setdefault(first, [0, 0, 0, 0])
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        month = months.get(line.period_start.replace(day=1))
        if month is None:
            continue
        carer = carer_store.get(database, line.carer_id)
        side = 0 if carer.employment_type is EmploymentType.EMPLOYED else 2
        month[side] += line.amount_cents
        month[side + 1] += line.minutes
    return PayMix(
        months=tuple(
            PayMixMonth(
                month_start=key,
                employed_cents=value[0],
                bank_cents=value[2],
                employed_minutes=value[1],
                bank_minutes=value[3],
            )
            for key, value in sorted(months.items())
        )
    )
