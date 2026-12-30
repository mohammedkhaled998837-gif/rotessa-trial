"""Which invoices are held in an open query, and for how long.

The dispute exposure report says what each contract holds and the settlement report says how long
the cleared ones waited. Neither names the invoice: one held four months is money the agency earned
and cannot spend, and a total by funder does not say which invoice to chase.

A query is open when it has no resolution on or before the day the report is run, and the wait runs
from the day it was opened.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OpenQuery:
    """One invoice held in a query nobody has resolved."""

    invoice_number: str
    amount_cents: int
    reason: str
    opened_on: date
    open_days: int


@dataclass(frozen=True, slots=True)
class DisputeOpen:
    """Every open query, the oldest first."""

    as_of: date
    rows: tuple[OpenQuery, ...]

    @property
    def held_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def queries(self) -> int:
        return len(self.rows)

    @property
    def oldest_days(self) -> int:
        return max((row.open_days for row in self.rows), default=0)


def dispute_open(database: Database, *, as_of: date) -> DisputeOpen:
    """Which invoices are held in a query as of a day."""
    rows: list[OpenQuery] = []
    for dispute in dispute_store.open_disputes(database, as_of=as_of):
        invoice = billing_store.get_invoice(database, dispute.invoice_id)
        rows.append(
            OpenQuery(
                invoice_number=invoice.number,
                amount_cents=dispute.amount_cents,
                reason=dispute.reason,
                opened_on=dispute.opened_on,
                open_days=(as_of - dispute.opened_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.open_days, row.invoice_number))
    return DisputeOpen(as_of=as_of, rows=tuple(rows))
