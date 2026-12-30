"""The credit notes issued against invoices that were withdrawn.

A void invoice asks for nothing, so a credit against it reduces nothing. The note still goes on
the ledger: the funder is told a further reduction of a claim that does not exist, and the credit
total the year-end reads is larger than the money ever owed.

A note counts when it was issued in the window and its invoice is void.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import credits as credit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CreditOnVoidInvoice:
    """One credit note against a claim that was withdrawn."""

    credit_id: str
    invoice_reference: str
    funder_reference: str
    issued_on: date
    amount_cents: int
    reason: str


@dataclass(frozen=True, slots=True)
class CreditOnVoid:
    """Every such note, the earliest first."""

    rows: tuple[CreditOnVoidInvoice, ...]

    @property
    def notes(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def credit_on_void_invoice(database: Database, *, start: date, end: date) -> CreditOnVoid:
    """Which credit notes in the window were issued against a void invoice."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        CreditOnVoidInvoice(
            credit_id=str(row["credit_id"]),
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            issued_on=coerce.day(str(row["issued_on"]), column="credit_notes.issued_on"),
            amount_cents=int(str(row["amount"])),
            reason=str(row["reason"]),
        )
        for row in credit_store.issued_on_void_invoices(database, start=start, end=end)
    ]
    return CreditOnVoid(rows=tuple(rows))
