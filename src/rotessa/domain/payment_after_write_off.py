"""The payments received after the balance was written off.

A write-off says the agency will not collect the rest. Money that arrives afterwards is money the
books already treated as lost: either the write-off was premature or the receipt is keyed against
the wrong invoice, and the loss stays on the month while the cash lands in another.

A payment counts when it was received in the window and its day is after a write-off on the same
invoice.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PaymentAfterWriteOff:
    """One receipt that landed after the loss was booked."""

    payment_id: str
    number: str
    funder_reference: str
    amount_cents: int
    received_on: date
    written_off_on: date

    @property
    def days_late(self) -> int:
        return (self.received_on - self.written_off_on).days


@dataclass(frozen=True, slots=True)
class PaymentAfterWriteOffReport:
    """Every such receipt."""

    rows: tuple[PaymentAfterWriteOff, ...]

    @property
    def payments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def payment_after_write_off(
    database: Database, *, start: date, end: date
) -> PaymentAfterWriteOffReport:
    """Which receipts arrived after the balance was given up on."""
    rows = [
        PaymentAfterWriteOff(
            payment_id=str(row["payment_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            received_on=date.fromisoformat(str(row["received_on"])),
            written_off_on=date.fromisoformat(str(row["written_off_on"])),
        )
        for row in payment_store.taken_after_the_balance_was_written_off(
            database, start=start, end=end
        )
    ]
    return PaymentAfterWriteOffReport(rows=tuple(rows))
