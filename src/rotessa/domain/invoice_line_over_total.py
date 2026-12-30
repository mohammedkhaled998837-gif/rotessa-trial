"""The invoices whose lines add up to more than the invoice asks for.

The lines are the invoice: their amounts add up to the total the funder is asked for. Lines that
add up to more bill for care nobody claimed, and the funder's own addition of the page disagrees
with the figure at the bottom of it.

An invoice counts when its period starts in the window, it is not void, and its lines add up to more
than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InvoiceLineOverTotal:
    """One invoice whose lines ask for too much."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    billed_cents: int

    @property
    def excess_cents(self) -> int:
        return self.billed_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class InvoiceLineOverTotalReport:
    """Every such invoice."""

    rows: tuple[InvoiceLineOverTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_cents(self) -> int:
        return sum(row.excess_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def invoice_line_over_total(
    database: Database, *, start: date, end: date
) -> InvoiceLineOverTotalReport:
    """Which invoices bill more on their lines than their total."""
    rows = [
        InvoiceLineOverTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            billed_cents=int(row["billed"]),
        )
        for row in billing_store.lines_over_the_invoice_total(database, start=start, end=end)
    ]
    return InvoiceLineOverTotalReport(rows=tuple(rows))
