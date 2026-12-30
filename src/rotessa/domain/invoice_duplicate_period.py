"""The funders billed twice for the same period.

A period is billed once. Two live invoices for the same fortnight are either a re-issue that never
voided the first, or a billing run that was made twice, and both ask the funder for the same money.
The second one is usually the one the funder queries, weeks later, after the first has been paid.

A period counts when more than one invoice that is not void covers it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store import coerce
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DuplicatedPeriod:
    """One funder-period claimed by more than one invoice."""

    funder_reference: str
    period_start: date
    period_end: date
    invoices: int
    numbers: str
    claimed_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceDuplicatePeriod:
    """Every such period, by funder."""

    rows: tuple[DuplicatedPeriod, ...]

    @property
    def periods(self) -> int:
        return len(self.rows)

    @property
    def extra_invoices(self) -> int:
        return sum(row.invoices - 1 for row in self.rows)

    @property
    def claimed_cents(self) -> int:
        return sum(row.claimed_cents for row in self.rows)


def invoice_duplicate_period(database: Database) -> InvoiceDuplicatePeriod:
    """Which funder-periods more than one live invoice claims."""
    rows = [
        DuplicatedPeriod(
            funder_reference=str(row["funder"]),
            period_start=coerce.day(str(row["period_start"]), column="invoices.period_start"),
            period_end=coerce.day(str(row["period_end"]), column="invoices.period_end"),
            invoices=int(str(row["invoices"])),
            numbers=str(row["numbers"]),
            claimed_cents=int(str(row["claimed"])),
        )
        for row in billing_store.duplicated_periods(database)
    ]
    return InvoiceDuplicatePeriod(rows=tuple(rows))
