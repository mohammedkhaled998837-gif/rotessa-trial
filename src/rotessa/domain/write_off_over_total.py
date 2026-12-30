"""The invoices given up on beyond what they asked for.

A write-off says the agency will not collect part of an invoice. More given up than the invoice asks
for is money written off that was never owed: the loss reads larger than the debt, and the margin
report carries it.

An invoice counts when a write-off against it was recorded in the window, it is not void, and the
write-offs add up to more than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffOverTotal:
    """One invoice written off past its own total."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    written_off_cents: int

    @property
    def excess_cents(self) -> int:
        return self.written_off_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class WriteOffOverTotalReport:
    """Every such invoice."""

    rows: tuple[WriteOffOverTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_cents(self) -> int:
        return sum(row.excess_cents for row in self.rows)


def write_off_over_total(database: Database, *, start: date, end: date) -> WriteOffOverTotalReport:
    """Which invoices were written off past their total."""
    rows = [
        WriteOffOverTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            written_off_cents=int(row["written_off"]),
        )
        for row in write_off_store.over_the_invoice_total(database, start=start, end=end)
    ]
    return WriteOffOverTotalReport(rows=tuple(rows))
