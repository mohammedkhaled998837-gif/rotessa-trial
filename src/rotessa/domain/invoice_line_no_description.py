"""The invoice lines that claim money for nothing named.

A line says which client, what care, how many visits and minutes, and at what rate. The
description is the "what care" part, and it is what a funder's finance team reads before they pay.
A line with no description is a number with a client reference beside it.

A line counts when its description is blank.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineWithoutDescription:
    """One invoice line with nothing said about the care."""

    number: str
    funder_reference: str
    client_reference: str
    minutes: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceLineNoDescription:
    """Every undescribed line, by invoice."""

    rows: tuple[LineWithoutDescription, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)


def invoice_line_no_description(database: Database) -> InvoiceLineNoDescription:
    """Which invoice lines carry no description."""
    rows: list[LineWithoutDescription] = []
    for invoice in billing_store.list_invoices(database):
        for line in billing_store.lines_for(database, invoice.id):
            if line.description.strip():
                continue
            rows.append(
                LineWithoutDescription(
                    number=invoice.number,
                    funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                    client_reference=line.client_reference,
                    minutes=line.minutes,
                    amount_cents=line.amount_cents,
                )
            )
    rows.sort(key=lambda row: (row.number, row.client_reference))
    return InvoiceLineNoDescription(rows=tuple(rows))
