"""The invoices whose instalments add up to less than the invoice asks for.

The instalments are the schedule the funder agreed to settle an invoice by, so they add up to its
total. A schedule that adds up to less leaves a balance nobody has a day to collect on: the
collection report stops at the last instalment and the rest is never chased.

An invoice counts when one of its instalments falls due in the window, it is not void, and the
instalments add up to less than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InstalmentUnderTotal:
    """One invoice whose schedule leaves a balance behind."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    scheduled_cents: int

    @property
    def short_cents(self) -> int:
        return self.total_cents - self.scheduled_cents


@dataclass(frozen=True, slots=True)
class InstalmentUnderTotalReport:
    """Every such invoice."""

    rows: tuple[InstalmentUnderTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def short_cents(self) -> int:
        return sum(row.short_cents for row in self.rows)


def instalment_under_total(
    database: Database, *, start: date, end: date
) -> InstalmentUnderTotalReport:
    """Which schedules leave a balance behind."""
    rows = [
        InstalmentUnderTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            scheduled_cents=int(row["scheduled"]),
        )
        for row in instalment_store.under_the_invoice_total(database, start=start, end=end)
    ]
    return InstalmentUnderTotalReport(rows=tuple(rows))
