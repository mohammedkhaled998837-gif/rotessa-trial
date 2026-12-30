"""The payments that cannot be matched to a remittance.

A funder pays three invoices with one transfer and sends a remittance advice listing them. The
reference on each payment is what ties the money to the advice. A payment with no reference is in
the bank and unaccounted for: somebody has to open the statement and guess, and if the guess is
wrong a client's invoice sits unpaid while another is credited twice.

A payment counts when it was received in the window and carries no reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentWithoutReference:
    """One payment with nothing tying it to an advice."""

    payment_id: str
    invoice_reference: str
    funder_reference: str
    received_on: date
    amount_cents: int
    method: str


@dataclass(frozen=True, slots=True)
class PaymentNoReference:
    """Every unreferenced payment in the window, the earliest first."""

    rows: tuple[PaymentWithoutReference, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def payment_no_reference(database: Database, *, start: date, end: date) -> PaymentNoReference:
    """Which payments received in the window carry no reference."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        PaymentWithoutReference(
            payment_id=str(row["payment_id"]),
            invoice_reference=str(row["invoice"]),
            funder_reference=str(row["funder"]),
            received_on=coerce.day(str(row["received_on"]), column="payments.received_on"),
            amount_cents=int(row["amount"]),
            method=str(row["method"]),
        )
        for row in payment_store.unreferenced_between(database, start=start, end=end)
    ]
    return PaymentNoReference(rows=tuple(rows))
