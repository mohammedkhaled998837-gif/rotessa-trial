"""The days a funder was never billed for, between two of its invoices.

A funder is billed for every day of care. Two consecutive invoices that leave days between
them are days nobody claimed: the visits were delivered, the carer was paid, and the money was
never asked for. The gap is invisible in the invoice list, which only shows what was billed.

A gap counts when two live invoices for one funder have days between the end of the earlier
period and the start of the later one, and no other invoice covers those days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PeriodGap:
    """One stretch of days between two invoices for the same funder."""

    funder_reference: str
    before_number: str
    before_end: date
    after_number: str
    after_start: date

    @property
    def days(self) -> int:
        return (self.after_start - self.before_end).days - 1


@dataclass(frozen=True, slots=True)
class InvoicePeriodGap:
    """Every such gap, by funder."""

    rows: tuple[PeriodGap, ...]

    @property
    def gaps(self) -> int:
        return len(self.rows)

    @property
    def days(self) -> int:
        return sum(row.days for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def invoice_period_gap(database: Database) -> InvoicePeriodGap:
    """Which stretches of days between invoices were never billed."""
    rows = [
        PeriodGap(
            funder_reference=str(row["funder"]),
            before_number=str(row["before_number"]),
            before_end=date.fromisoformat(str(row["before_end"])),
            after_number=str(row["after_number"]),
            after_start=date.fromisoformat(str(row["after_start"])),
        )
        for row in billing_store.period_gaps(database)
    ]
    return InvoicePeriodGap(rows=tuple(rows))
