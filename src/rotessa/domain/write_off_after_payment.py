"""The write-offs booked on an invoice the funder had already paid in full.

A write-off says the agency gave up on money it could not collect. One booked on an invoice that was
already paid in full writes off a debt that no longer exists, and the loss lands on a month whose
cash already arrived.

A write-off counts when it was recorded in the window, its invoice is not void, and the payments
against that invoice add up to its total or more.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import write_offs as write_off_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class WriteOffAfterPayment:
    """One loss booked on a bill that was already settled."""

    write_off_id: str
    number: str
    funder_reference: str
    amount_cents: int
    written_off_on: date
    received_cents: int
    total_cents: int


@dataclass(frozen=True, slots=True)
class WriteOffAfterPaymentReport:
    """Every such write-off."""

    rows: tuple[WriteOffAfterPayment, ...]

    @property
    def write_offs(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def write_off_after_payment(
    database: Database, *, start: date, end: date
) -> WriteOffAfterPaymentReport:
    """Which write-offs were booked on a paid invoice."""
    rows = [
        WriteOffAfterPayment(
            write_off_id=str(row["write_off_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            amount_cents=int(row["amount"]),
            written_off_on=date.fromisoformat(str(row["written_off_on"])),
            received_cents=int(row["received"]),
            total_cents=int(row["total"]),
        )
        for row in write_off_store.recorded_after_the_invoice_was_paid(
            database, start=start, end=end
        )
    ]
    return WriteOffAfterPaymentReport(rows=tuple(rows))
