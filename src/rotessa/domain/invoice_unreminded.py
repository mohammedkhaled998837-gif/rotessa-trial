"""The invoices that fell due and were never chased.

The reminder pace report counts how often reminders go out and the invoice overdue report says
what is late. Neither names the invoice nobody wrote to the funder about: it fell due, it still
owes money, and the file holds no reminder at all, so the chase depends on somebody remembering.

An invoice counts when it fell due inside the window, still owes money on the last day of the
window, and has no reminder recorded against it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnchasedInvoice:
    """One invoice that fell due and was never chased."""

    number: str
    funder_reference: str
    due_on: date
    days_late: int
    due_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceUnreminded:
    """Every invoice due in the window with no reminder, the oldest first."""

    rows: tuple[UnchasedInvoice, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def due_cents(self) -> int:
        return sum(row.due_cents for row in self.rows)


def invoice_unreminded(database: Database, *, start: date, end: date) -> InvoiceUnreminded:
    """Which invoices fell due in the window and were never chased."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[UnchasedInvoice] = []
    for invoice in billing_store.list_invoices(database):
        if invoice.due_on is None or not start <= invoice.due_on <= end:
            continue
        due = billing_store.outstanding(database, invoice.id)
        if due <= 0:
            continue
        if reminder_store.last_sent_on(database, invoice.id) is not None:
            continue
        rows.append(
            UnchasedInvoice(
                number=invoice.number,
                funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                due_on=invoice.due_on,
                days_late=(end - invoice.due_on).days,
                due_cents=due,
            )
        )
    rows.sort(key=lambda row: (row.due_on, row.number))
    return InvoiceUnreminded(rows=tuple(rows))
