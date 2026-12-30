"""The disputes opened on an invoice that was voided.

A void invoice is one the agency withdrew: nothing is owed on it, so nothing can be queried on it
either. A dispute against one holds back money that is not being asked for, and the open-query total
reads as a funder withholding a debt that no longer exists.

A dispute counts when it was opened in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DisputeOnVoidInvoice:
    """One query held against a withdrawn invoice."""

    dispute_id: str
    number: str
    funder_reference: str
    amount_cents: int
    opened_on: date
    reason: str


@dataclass(frozen=True, slots=True)
class DisputeOnVoidInvoiceReport:
    """Every such dispute."""

    rows: tuple[DisputeOnVoidInvoice, ...]

    @property
    def disputes(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def dispute_on_void_invoice(
    database: Database, *, start: date, end: date
) -> DisputeOnVoidInvoiceReport:
    """Which queries are held against a void invoice."""
    rows = [
        DisputeOnVoidInvoice(
            dispute_id=str(row["dispute_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            opened_on=date.fromisoformat(str(row["opened_on"])),
            reason=str(row["reason"]),
        )
        for row in dispute_store.on_void_invoices(database, start=start, end=end)
    ]
    return DisputeOnVoidInvoiceReport(rows=tuple(rows))
