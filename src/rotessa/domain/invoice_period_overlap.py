"""The funders with two live invoices whose periods overlap.

Two invoices for the same fortnight are caught by the duplicate report. Two invoices whose periods
only overlap, a fortnight billed inside a month, are the same money claimed twice with different
boundaries: neither invoice looks wrong on its own, and the funder pays one of them and queries the
other weeks later.

A pair counts when both invoices are live, belong to the same funder, and their periods share a day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store import coerce
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverlappingPeriod:
    """One pair of invoices that claim the same days."""

    funder_reference: str
    first_number: str
    second_number: str
    first_start: date
    first_end: date
    second_start: date
    second_end: date
    claimed_cents: int


@dataclass(frozen=True, slots=True)
class InvoicePeriodOverlap:
    """Every such pair, by funder."""

    rows: tuple[OverlappingPeriod, ...]

    @property
    def pairs(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})

    @property
    def claimed_cents(self) -> int:
        return sum(row.claimed_cents for row in self.rows)


def invoice_period_overlap(database: Database) -> InvoicePeriodOverlap:
    """Which live invoices for one funder claim overlapping days."""
    rows = [
        OverlappingPeriod(
            funder_reference=str(row["funder"]),
            first_number=str(row["first_number"]),
            second_number=str(row["second_number"]),
            first_start=coerce.day(str(row["first_start"]), column="invoices.period_start"),
            first_end=coerce.day(str(row["first_end"]), column="invoices.period_end"),
            second_start=coerce.day(str(row["second_start"]), column="invoices.period_start"),
            second_end=coerce.day(str(row["second_end"]), column="invoices.period_end"),
            claimed_cents=int(str(row["claimed"])),
        )
        for row in billing_store.overlapping_periods(database)
    ]
    return InvoicePeriodOverlap(rows=tuple(rows))
