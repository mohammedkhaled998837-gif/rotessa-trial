"""The invoices whose instalments add up to more than the invoice asks for.

The instalments are the schedule the funder agreed to settle an invoice by, so they add up to
its total. A schedule that adds up to more asks the funder for money the invoice does not: the
collection report counts it as due.

An invoice counts when one of its instalments falls due in the window, it is not void, and the
instalments add up to more than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InstalmentOverTotal:
    """One invoice whose schedule asks for too much."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    scheduled_cents: int

    @property
    def excess_cents(self) -> int:
        return self.scheduled_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class InstalmentOverTotalReport:
    """Every such invoice."""

    rows: tuple[InstalmentOverTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_cents(self) -> int:
        return sum(row.excess_cents for row in self.rows)


def instalment_over_total(
    database: Database, *, start: date, end: date
) -> InstalmentOverTotalReport:
    """Which schedules ask for more than their invoice."""
    rows = [
        InstalmentOverTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            scheduled_cents=int(row["scheduled"]),
        )
        for row in instalment_store.over_the_invoice_total(database, start=start, end=end)
    ]
    return InstalmentOverTotalReport(rows=tuple(rows))
