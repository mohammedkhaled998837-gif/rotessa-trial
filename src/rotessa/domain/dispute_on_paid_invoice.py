"""The disputes opened on invoices that were already paid.

A dispute is money the funder is holding back while they query it. On an invoice already paid
there is nothing left to hold back: either the payment landed against the wrong invoice, or the
invoice was settled with the argument still standing. Either way the dispute stays open against a
debt of zero, and the exposure report counts it as money at risk when none is.

A dispute counts when it was opened in the window and its invoice is paid.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class DisputeOnPaidInvoice:
    """One dispute standing against an invoice that is settled."""

    dispute_id: str
    invoice_reference: str
    funder_reference: str
    opened_on: date
    amount_cents: int
    reason: str
    state: str


@dataclass(frozen=True, slots=True)
class DisputeOnPaid:
    """Every such dispute, the earliest first."""

    rows: tuple[DisputeOnPaidInvoice, ...]

    @property
    def disputes(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def dispute_on_paid_invoice(database: Database, *, start: date, end: date) -> DisputeOnPaid:
    """Which disputes in the window were opened on a paid invoice."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        DisputeOnPaidInvoice(
            dispute_id=str(row["dispute_id"]),
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            opened_on=coerce.day(str(row["opened_on"]), column="disputes.opened_on"),
            amount_cents=int(str(row["amount"])),
            reason=str(row["reason"]),
            state=str(row["state"]),
        )
        for row in dispute_store.opened_on_paid_invoices(database, start=start, end=end)
    ]
    return DisputeOnPaid(rows=tuple(rows))
