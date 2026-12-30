"""The refunds sent back against an invoice that was voided.

A void invoice is one the agency withdrew: nothing is owed on it, so nothing is returned against it
either. A refund on one sends money out for a bill that no longer exists, and the cash report counts
it as a return of money that was never owed.

A refund counts when it went back in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import refunds as refund_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundOnVoidInvoice:
    """One return of money on a withdrawn invoice."""

    refund_id: str
    number: str
    funder_reference: str
    amount_cents: int
    refunded_on: date
    reason: str


@dataclass(frozen=True, slots=True)
class RefundOnVoidInvoiceReport:
    """Every such refund."""

    rows: tuple[RefundOnVoidInvoice, ...]

    @property
    def refunds(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def refund_on_void_invoice(
    database: Database, *, start: date, end: date
) -> RefundOnVoidInvoiceReport:
    """Which refunds went back against a void invoice."""
    rows = [
        RefundOnVoidInvoice(
            refund_id=str(row["refund_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            refunded_on=date.fromisoformat(str(row["refunded_on"])),
            reason=str(row["reason"]),
        )
        for row in refund_store.on_void_invoices(database, start=start, end=end)
    ]
    return RefundOnVoidInvoiceReport(rows=tuple(rows))
