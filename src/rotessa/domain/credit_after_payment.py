"""The credits issued on an invoice the funder had already paid in full.

A credit concedes part of a bill the funder owes. One issued on a bill already paid in full concedes
money the agency is holding, so it becomes a refund owed back, and the credit report counts a
concession on a debt that had already been settled.

A credit counts when it was issued in the window, its invoice is not void, and the payments against
that invoice add up to its total or more.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import credits as credit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CreditAfterPayment:
    """One concession on a bill that was already settled."""

    credit_id: str
    number: str
    funder_reference: str
    amount_cents: int
    issued_on: date
    received_cents: int
    total_cents: int


@dataclass(frozen=True, slots=True)
class CreditAfterPaymentReport:
    """Every such credit."""

    rows: tuple[CreditAfterPayment, ...]

    @property
    def credits(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def credit_after_payment(database: Database, *, start: date, end: date) -> CreditAfterPaymentReport:
    """Which credits were issued on a paid invoice."""
    rows = [
        CreditAfterPayment(
            credit_id=str(row["credit_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            issued_on=date.fromisoformat(str(row["issued_on"])),
            received_cents=int(row["received"]),
            total_cents=int(row["total"]),
        )
        for row in credit_store.issued_after_the_invoice_was_paid(database, start=start, end=end)
    ]
    return CreditAfterPaymentReport(rows=tuple(rows))
