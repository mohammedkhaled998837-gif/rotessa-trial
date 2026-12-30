"""The money taken against invoices that were withdrawn.

A void invoice was withdrawn: the claim never stood, the funder owes nothing, and the visits it
covered are either re-billed or written off. Money received against one is money the funder paid for
something the agency says it never billed. It has to go back, or be applied to the invoice that
replaced it, and nothing in the ageing report will ever mention it again.

A payment counts when it was received in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentOnVoidInvoice:
    """One payment against an invoice that was withdrawn."""

    payment_id: str
    invoice_reference: str
    funder_reference: str
    received_on: date
    amount_cents: int
    method: str


@dataclass(frozen=True, slots=True)
class PaymentOnVoid:
    """Every such payment, the earliest first."""

    rows: tuple[PaymentOnVoidInvoice, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def payment_on_void_invoice(database: Database, *, start: date, end: date) -> PaymentOnVoid:
    """Which payments received in the window were taken against a void invoice."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        PaymentOnVoidInvoice(
            payment_id=str(row["payment_id"]),
            invoice_reference=str(row["invoice"]),
            funder_reference=str(row["funder"]),
            received_on=coerce.day(str(row["received_on"]), column="payments.received_on"),
            amount_cents=int(str(row["amount"])),
            method=str(row["method"]),
        )
        for row in payment_store.taken_on_void_invoices(database, start=start, end=end)
    ]
    return PaymentOnVoid(rows=tuple(rows))
