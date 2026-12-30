"""The invoices that fall due before they were issued.

The due date is the issue date plus the funder's terms, so it can never come first. An invoice that
falls due before it went out was keyed by hand or issued against terms that changed afterwards: the
ageing report puts it straight into arrears, the chase goes out the day the invoice does, and the
funder is asked to pay before they were told.

An invoice counts when it was issued in the window, it is not void, and its due date is before its
issue date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import coerce
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InvoiceDueBeforeIssued:
    """One invoice that was due before it existed."""

    invoice_reference: str
    funder_reference: str
    issued_on: date
    due_on: date
    amount_cents: int
    state: str

    @property
    def days_backwards(self) -> int:
        return (self.issued_on - self.due_on).days


@dataclass(frozen=True, slots=True)
class InvoiceDueBeforeIssuedReport:
    """Every such invoice, the earliest first."""

    rows: tuple[InvoiceDueBeforeIssued, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def invoice_due_before_issued(
    database: Database, *, start: date, end: date
) -> InvoiceDueBeforeIssuedReport:
    """Which invoices in the window fell due before they were issued."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        InvoiceDueBeforeIssued(
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            issued_on=coerce.day(str(row["issued_on"]), column="invoices.issued_on"),
            due_on=coerce.day(str(row["due_on"]), column="invoices.due_on"),
            amount_cents=int(str(row["amount"])),
            state=str(row["state"]),
        )
        for row in billing_store.due_before_issued(database, start=start, end=end)
    ]
    return InvoiceDueBeforeIssuedReport(rows=tuple(rows))
