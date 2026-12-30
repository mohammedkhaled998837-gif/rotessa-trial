"""The invoice lines billed to a client reference nobody owns.

The line carries the reference as text, not as a link. A line written with a reference no client
record answers to is money claimed for a client the office cannot find: the funder queries it, the
visit it covers is never matched to anybody's record, and the report that prices the plan counts a
client that does not exist.

A line counts when its client reference matches no client record.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.store import billing as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineForUnknownClient:
    """One invoice line naming a client nobody owns."""

    invoice_reference: str
    funder_reference: str
    client_reference: str
    description: str
    amount_cents: int
    state: str


@dataclass(frozen=True, slots=True)
class InvoiceLineUnknownClient:
    """Every such line, by invoice."""

    rows: tuple[LineForUnknownClient, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def references(self) -> int:
        return len({row.client_reference for row in self.rows})


def invoice_line_unknown_client(database: Database) -> InvoiceLineUnknownClient:
    """Which invoice lines name a client reference nobody owns."""
    rows = [
        LineForUnknownClient(
            invoice_reference=str(row["number"]),
            funder_reference=str(row["funder"]),
            client_reference=str(row["client"]),
            description=str(row["description"]),
            amount_cents=int(str(row["amount_cents"])),
            state=str(row["state"]),
        )
        for row in billing_store.lines_for_unknown_clients(database)
    ]
    return InvoiceLineUnknownClient(rows=tuple(rows))
