"""The invoices that claim money without saying what for.

An invoice is raised from the visits a period delivered. One that went out with no lines has a total
nobody can check, a funder who cannot reconcile it, and a dispute waiting to happen: the amount is
on the document and the reason is not.

An invoice counts when it has been issued and holds no lines at all.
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
class EmptyInvoice:
    """One issued invoice with nothing on it."""

    number: str
    funder_reference: str
    issued_on: date | None
    total_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceNoLines:
    """Every issued invoice with no lines, the largest claim first."""

    rows: tuple[EmptyInvoice, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def total_cents(self) -> int:
        return sum(row.total_cents for row in self.rows)


def invoice_no_lines(database: Database) -> InvoiceNoLines:
    """Which issued invoices hold no lines."""
    rows: list[EmptyInvoice] = []
    for invoice in billing_store.list_invoices(database):
        if invoice.state in DRAFT_OR_VOID:
            continue
        if billing_store.lines_for(database, invoice.id):
            continue
        rows.append(
            EmptyInvoice(
                number=invoice.number,
                funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                issued_on=invoice.issued_on,
                total_cents=invoice.total_cents,
            )
        )
    rows.sort(key=lambda row: (-row.total_cents, row.number))
    return InvoiceNoLines(rows=tuple(rows))
