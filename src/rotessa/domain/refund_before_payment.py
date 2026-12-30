"""The refunds that went back before the invoice took any money.

A refund returns money the funder has already paid. One dated before the first receipt on its
invoice returns money that never arrived: the refund reads as settled and the cash report counts it,
while the funder's payment is still out there.

A refund counts when it falls in the window and its day is before the first payment received on its
invoice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import refunds as refund_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundBeforePayment:
    """One refund that went back before any money came in."""

    refund_id: str
    number: str
    funder_reference: str
    amount_cents: int
    refunded_on: date
    first_paid_on: date

    @property
    def days_early(self) -> int:
        return (self.first_paid_on - self.refunded_on).days


@dataclass(frozen=True, slots=True)
class RefundBeforePaymentReport:
    """Every such refund."""

    rows: tuple[RefundBeforePayment, ...]

    @property
    def refunds(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def refund_before_payment(
    database: Database, *, start: date, end: date
) -> RefundBeforePaymentReport:
    """Which refunds went back before the invoice was paid."""
    rows = [
        RefundBeforePayment(
            refund_id=str(row["refund_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            refunded_on=date.fromisoformat(str(row["refunded_on"])),
            first_paid_on=date.fromisoformat(str(row["first_paid"])),
        )
        for row in refund_store.refunded_before_payment(database, start=start, end=end)
    ]
    return RefundBeforePaymentReport(rows=tuple(rows))
