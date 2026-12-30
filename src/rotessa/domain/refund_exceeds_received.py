"""The invoices that gave back more than they took in.

A refund returns money the funder paid. Sending back more than was received is paying out money the
agency never had: it happens when a refund is keyed twice, when a credit is refunded as well as
applied, or when the wrong invoice is picked. The funder is quids in and nobody notices until the
bank reconciliation.

An invoice counts when a refund went out in the window and the refunds on it add up to more than the
payments received on it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundBeyondReceived:
    """One invoice that gave back more than it took."""

    invoice_reference: str
    funder_reference: str
    received_cents: int
    refunded_cents: int
    last_refund_on: date

    @property
    def over_cents(self) -> int:
        return self.refunded_cents - self.received_cents


@dataclass(frozen=True, slots=True)
class RefundExceedsReceived:
    """Every such invoice, by number."""

    rows: tuple[RefundBeyondReceived, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def over_cents(self) -> int:
        return sum(row.over_cents for row in self.rows)


def refund_exceeds_received(database: Database, *, start: date, end: date) -> RefundExceedsReceived:
    """Which invoices refunded more than they received."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        RefundBeyondReceived(
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            received_cents=int(str(row["received"])),
            refunded_cents=int(str(row["refunded"])),
            last_refund_on=coerce.day(str(row["last_refund"]), column="refunds.refunded_on"),
        )
        for row in refund_store.more_than_received(database, start=start, end=end)
    ]
    return RefundExceedsReceived(rows=tuple(rows))
