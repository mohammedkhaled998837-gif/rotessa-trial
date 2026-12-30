"""The invoices that took the same money twice on one day.

Two payments of the same amount on the same day against one invoice are either two transfers that
really happened or the same one keyed twice. The bank statement is the only thing that can tell them
apart, and by the time anybody looks the funder has been credited twice and the invoice shows paid
when it is not.

A group counts when one invoice took the same amount more than once on the same day inside the
window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RepeatedPayment:
    """One invoice-day-amount that arrived more than once."""

    invoice_reference: str
    funder_reference: str
    received_on: date
    amount_cents: int
    payments: int


@dataclass(frozen=True, slots=True)
class PaymentDuplicate:
    """Every such group, the earliest first."""

    rows: tuple[RepeatedPayment, ...]

    @property
    def groups(self) -> int:
        return len(self.rows)

    @property
    def extra_payments(self) -> int:
        return sum(row.payments - 1 for row in self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents * (row.payments - 1) for row in self.rows)


def payment_duplicate(database: Database, *, start: date, end: date) -> PaymentDuplicate:
    """Which invoices took the same amount more than once in a day."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        RepeatedPayment(
            invoice_reference=str(row["invoice"]),
            funder_reference=str(row["funder"]),
            received_on=coerce.day(str(row["received_on"]), column="payments.received_on"),
            amount_cents=int(str(row["amount"])),
            payments=int(str(row["payments"])),
        )
        for row in payment_store.repeated_payments(database, start=start, end=end)
    ]
    return PaymentDuplicate(rows=tuple(rows))
