"""The carers with two live pay lines whose periods overlap.

Two live lines for the same fortnight are refused by the table itself. Two lines whose periods only
overlap, a week inside a fortnight, are allowed, and they pay the same visits twice: the run adds up
both lines, the carer is paid for hours they worked once, and the variance shows up at the year end
as a number nobody can trace.

A pair counts when both lines are live, belong to the same carer, and their periods share a day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import coerce
from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverlappingPayPeriod:
    """One pair of pay lines that pay the same days."""

    carer_reference: str
    first_start: date
    first_end: date
    second_start: date
    second_end: date
    paid_cents: int


@dataclass(frozen=True, slots=True)
class PayLinePeriodOverlap:
    """Every such pair, by carer."""

    rows: tuple[OverlappingPayPeriod, ...]

    @property
    def pairs(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def paid_cents(self) -> int:
        return sum(row.paid_cents for row in self.rows)


def pay_line_period_overlap(database: Database) -> PayLinePeriodOverlap:
    """Which live pay lines for one carer pay overlapping days."""
    rows = [
        OverlappingPayPeriod(
            carer_reference=carer_store.get(database, str(row["carer"])).reference,
            first_start=coerce.day(str(row["first_start"]), column="pay_lines.period_start"),
            first_end=coerce.day(str(row["first_end"]), column="pay_lines.period_end"),
            second_start=coerce.day(str(row["second_start"]), column="pay_lines.period_start"),
            second_end=coerce.day(str(row["second_end"]), column="pay_lines.period_end"),
            paid_cents=int(str(row["paid"])),
        )
        for row in pay_line_store.overlapping_periods(database)
    ]
    return PayLinePeriodOverlap(rows=tuple(rows))
