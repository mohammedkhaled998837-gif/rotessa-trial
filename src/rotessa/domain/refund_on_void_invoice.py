"""Refunds left unmatched on withdrawn invoices."""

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
