"""The write-offs recorded against an invoice that was voided.

A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be given up on it
either. A write-off against one adds a loss to the books that the debt never carried, and the margin
report counts it.

A write-off counts when it was recorded in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffOnVoidInvoice:
    """One loss booked against a withdrawn invoice."""

    write_off_id: str
    number: str
    funder_reference: str
    amount_cents: int
    written_off_on: date
    reason: str


@dataclass(frozen=True, slots=True)
class WriteOffOnVoidInvoiceReport:
    """Every such write-off."""

    rows: tuple[WriteOffOnVoidInvoice, ...]

    @property
    def write_offs(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def write_off_on_void_invoice(
    database: Database, *, start: date, end: date
) -> WriteOffOnVoidInvoiceReport:
    """Which write-offs were booked against a void invoice."""
    rows = [
        WriteOffOnVoidInvoice(
            write_off_id=str(row["write_off_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            written_off_on=date.fromisoformat(str(row["written_off_on"])),
            reason=str(row["reason"]),
        )
        for row in write_off_store.on_void_invoices(database, start=start, end=end)
    ]
    return WriteOffOnVoidInvoiceReport(rows=tuple(rows))
