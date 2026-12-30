"""The invoices that took more money than they ask for.

An invoice asks for a total and the payments settle it. Money received past that total is money the
funder does not owe: a payment keyed against the wrong invoice, a duplicate receipt, or a settlement
of the following month's invoice entered on this one. The invoice reads as settled either way, so
nothing prompts anybody to look.

An invoice counts when a payment against it was received in the window, it is not void, and the
payments against it add up to more than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentOverInvoice:
    """One invoice that took more than it asks for."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    received_cents: int

    @property
    def excess_cents(self) -> int:
        return self.received_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class PaymentOverInvoiceReport:
    """Every such invoice."""

    rows: tuple[PaymentOverInvoice, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_cents(self) -> int:
        return sum(row.excess_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def payment_over_invoice(database: Database, *, start: date, end: date) -> PaymentOverInvoiceReport:
    """Which invoices took more than they ask for."""
    rows = [
        PaymentOverInvoice(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            received_cents=int(row["received"]),
        )
        for row in payment_store.over_the_invoice_total(database, start=start, end=end)
    ]
    return PaymentOverInvoiceReport(rows=tuple(rows))
