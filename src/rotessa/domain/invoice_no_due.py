"""The invoices that went out with no date to pay them by.

Every ageing, chase and cash report reads a due date. An invoice with no due date is invisible
to all of them: it is not late, it is not in the aged debt, and no reminder is ever due, while
the funder holds a document that asks for money and names no day.

An invoice counts when it was asked for and carries no due date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

DRAFT_OR_VOID = (InvoiceState.DRAFT, InvoiceState.VOID)


@dataclass(frozen=True, slots=True)
class InvoiceWithoutDue:
    """One invoice with no day to pay it by."""

    number: str
    funder_reference: str
    issued_on: date | None
    total_cents: int
    outstanding_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceNoDue:
    """Every invoice with no due date, the largest still owed first."""

    rows: tuple[InvoiceWithoutDue, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def outstanding_cents(self) -> int:
        return sum(row.outstanding_cents for row in self.rows)


def invoice_no_due(database: Database) -> InvoiceNoDue:
    """Which invoices were asked for with no due date."""
    rows: list[InvoiceWithoutDue] = []
    for invoice in billing_store.list_invoices(database):
        if invoice.state in DRAFT_OR_VOID or invoice.due_on is not None:
            continue
        rows.append(
            InvoiceWithoutDue(
                number=invoice.number,
                funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                issued_on=invoice.issued_on,
                total_cents=invoice.total_cents,
                outstanding_cents=billing_store.outstanding(database, invoice.id),
            )
        )
    rows.sort(key=lambda row: (-row.outstanding_cents, row.number))
    return InvoiceNoDue(rows=tuple(rows))
