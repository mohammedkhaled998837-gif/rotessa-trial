"""The refunds sent on invoices that had already been written off.

Writing an invoice off is the agency deciding not to collect the rest of it. Sending money back on
the same invoice is the opposite decision taken on the same debt, and the two together are a ledger
nobody can read: the funder was told the balance was gone and then handed cash.

A refund counts when it was sent in the window and its invoice is written off.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import refunds as refund_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefundAfterWriteOff:
    """One refund sent against a debt that was already given up."""

    refund_id: str
    invoice_reference: str
    funder_reference: str
    refunded_on: date
    amount_cents: int
    reason: str


@dataclass(frozen=True, slots=True)
class RefundAfterWriteOffReport:
    """Every such refund, the earliest first."""

    rows: tuple[RefundAfterWriteOff, ...]

    @property
    def refunds(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def refund_after_write_off(
    database: Database, *, start: date, end: date
) -> RefundAfterWriteOffReport:
    """Which refunds in the window were sent on a written-off invoice."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        RefundAfterWriteOff(
            refund_id=str(row["refund_id"]),
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            refunded_on=coerce.day(str(row["refunded_on"]), column="refunds.refunded_on"),
            amount_cents=int(str(row["amount_cents"])),
            reason=str(row["reason"]),
        )
        for row in refund_store.sent_after_write_off(database, start=start, end=end)
    ]
    return RefundAfterWriteOffReport(rows=tuple(rows))
