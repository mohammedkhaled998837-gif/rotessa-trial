"""The payments received before the period they settle had begun.

An invoice bills a period of care and is settled after that care was delivered. Money received
before the period began settles a bill for work that had not been done: either the period on the
invoice is wrong or the receipt belongs to a different invoice.

A payment counts when it was received in the window and its day is before the invoice's period
start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentBeforePeriod:
    """One receipt that came before the care it pays for."""

    payment_id: str
    number: str
    funder_reference: str
    amount_cents: int
    received_on: date
    period_start: date

    @property
    def days_early(self) -> int:
        return (self.period_start - self.received_on).days


@dataclass(frozen=True, slots=True)
class PaymentBeforePeriodReport:
    """Every such receipt."""

    rows: tuple[PaymentBeforePeriod, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def payment_before_period_start(
    database: Database, *, start: date, end: date
) -> PaymentBeforePeriodReport:
    """Which receipts came before their period began."""
    rows = [
        PaymentBeforePeriod(
            payment_id=str(row["payment_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            received_on=date.fromisoformat(str(row["received_on"])),
            period_start=date.fromisoformat(str(row["period_start"])),
        )
        for row in payment_store.taken_before_the_period_started(database, start=start, end=end)
    ]
    return PaymentBeforePeriodReport(rows=tuple(rows))
