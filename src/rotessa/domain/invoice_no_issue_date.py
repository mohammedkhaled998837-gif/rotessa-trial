"""The invoices that claim money without saying when they were sent.

An issued invoice carries the day it went out: it is what the ageing runs from, what the
reminder timeline is measured against, and what a funder's finance team asks for when the number
is queried. An invoice in an issued state with no issue date is on the books and undated.

An invoice counts when it is past draft and carries no issue date.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import InvoiceState
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

UNDATED = (InvoiceState.DRAFT, InvoiceState.VOID)


@dataclass(frozen=True, slots=True)
class InvoiceWithoutIssueDate:
    """One invoice on the books with no day it went out."""

    number: str
    funder_reference: str
    state: str
    total_cents: int
    outstanding_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceNoIssueDate:
    """Every undated invoice, the largest still owed first."""

    rows: tuple[InvoiceWithoutIssueDate, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def outstanding_cents(self) -> int:
        return sum(row.outstanding_cents for row in self.rows)


def invoice_no_issue_date(database: Database) -> InvoiceNoIssueDate:
    """Which invoices carry no issue date."""
    rows: list[InvoiceWithoutIssueDate] = []
    for invoice in billing_store.list_invoices(database):
        if invoice.state in UNDATED or invoice.issued_on is not None:
            continue
        rows.append(
            InvoiceWithoutIssueDate(
                number=invoice.number,
                funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                state=str(invoice.state),
                total_cents=invoice.total_cents,
                outstanding_cents=billing_store.outstanding(database, invoice.id),
            )
        )
    rows.sort(key=lambda row: (-row.outstanding_cents, row.number))
    return InvoiceNoIssueDate(rows=tuple(rows))
