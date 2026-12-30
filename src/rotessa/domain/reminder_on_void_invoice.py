"""The reminders sent about an invoice that was voided.

A void invoice is one the agency withdrew: nothing is owed on it. A reminder about one chases a
funder for money the agency has already said it is not owed, which reads as a ledger nobody is
keeping.

A reminder counts when it was sent in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import reminders as reminder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ReminderOnVoidInvoice:
    """One chase about a withdrawn invoice."""

    reminder_id: str
    number: str
    funder_reference: str
    sent_on: date
    total_cents: int


@dataclass(frozen=True, slots=True)
class ReminderOnVoidInvoiceReport:
    """Every such reminder."""

    rows: tuple[ReminderOnVoidInvoice, ...]

    @property
    def reminders(self) -> int:
        return len(self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def reminder_on_void_invoice(
    database: Database, *, start: date, end: date
) -> ReminderOnVoidInvoiceReport:
    """Which reminders chased a void invoice."""
    rows = [
        ReminderOnVoidInvoice(
            reminder_id=str(row["reminder_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sent_on=date.fromisoformat(str(row["sent_on"])),
            total_cents=int(row["total"]),
        )
        for row in reminder_store.sent_on_void_invoices(database, start=start, end=end)
    ]
    return ReminderOnVoidInvoiceReport(rows=tuple(rows))
