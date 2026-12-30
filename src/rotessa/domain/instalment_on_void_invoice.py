"""The instalments still scheduled against an invoice that was voided.

A void invoice is one the agency withdrew: nothing is owed on it. An instalment still scheduled
against it is a collection the ledger will chase, and the funder is asked for money on a bill that
no longer exists.

An instalment counts when it falls due in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import instalments as instalment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InstalmentOnVoidInvoice:
    """One scheduled collection on a withdrawn invoice."""

    instalment_id: str
    number: str
    funder_reference: str
    sequence: int
    amount_cents: int
    due_on: date


@dataclass(frozen=True, slots=True)
class InstalmentOnVoidInvoiceReport:
    """Every such instalment."""

    rows: tuple[InstalmentOnVoidInvoice, ...]

    @property
    def instalments(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def instalment_on_void_invoice(
    database: Database, *, start: date, end: date
) -> InstalmentOnVoidInvoiceReport:
    """Which instalments are still scheduled on a void invoice."""
    rows = [
        InstalmentOnVoidInvoice(
            instalment_id=str(row["instalment_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            sequence=int(row["sequence"]),
            amount_cents=int(row["amount"]),
            due_on=date.fromisoformat(str(row["due_on"])),
        )
        for row in instalment_store.on_void_invoices(database, start=start, end=end)
    ]
    return InstalmentOnVoidInvoiceReport(rows=tuple(rows))
