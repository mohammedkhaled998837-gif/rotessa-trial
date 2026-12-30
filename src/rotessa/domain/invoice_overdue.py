"""Which invoices are past their due day, and how long each funder has had them.

The aged debt report bands the money owed and the arrears headroom report says how much is left
before a funder's cap. Neither names the invoice: a funder holding one invoice for ninety days is a
call to make, and the same money across four invoices is a normal month.

An invoice counts when its due day is on or before the day the report is run and money is still due
on it, and the wait runs from the due day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverdueInvoice:
    """One invoice still owing money after its due day."""

    number: str
    funder_reference: str
    due_on: date
    due_cents: int
    days_late: int


@dataclass(frozen=True, slots=True)
class InvoiceOverdue:
    """Every overdue invoice, the longest late first."""

    as_of: date
    rows: tuple[OverdueInvoice, ...]

    @property
    def due_cents(self) -> int:
        return sum(row.due_cents for row in self.rows)

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})

    @property
    def worst_days_late(self) -> int:
        return max((row.days_late for row in self.rows), default=0)


def invoice_overdue(database: Database, *, as_of: date) -> InvoiceOverdue:
    """Which invoices are past their due day as of a day."""
    rows = [
        OverdueInvoice(
            number=invoice.number,
            funder_reference=invoice.funder_reference,
            due_on=invoice.due_on,
            due_cents=invoice.due_cents,
            days_late=(as_of - invoice.due_on).days,
        )
        for invoice in billing_store.ageing(database, as_of=as_of)
    ]
    rows.sort(key=lambda row: (-row.days_late, row.number))
    return InvoiceOverdue(as_of=as_of, rows=tuple(rows))
