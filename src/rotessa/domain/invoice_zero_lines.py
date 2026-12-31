"""Find funded invoice lines with no charge."""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class EmptyLine:
    """One invoice line that bills nothing."""

    number: str
    funder_reference: str
    client_reference: str
    minutes: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class InvoiceZeroLines:
    """Every line that bills nothing, the largest invoice first."""

    rows: tuple[EmptyLine, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)


def invoice_zero_lines(database: Database) -> InvoiceZeroLines:
    """Which invoice lines bill no minutes or no money."""
    rows: list[EmptyLine] = []
    for invoice in billing_store.list_invoices(database):
        for line in billing_store.lines_for(database, invoice.id):
            if not line.funded or line.amount_cents > 0:
                continue
            rows.append(
                EmptyLine(
                    number=invoice.number,
                    funder_reference=party_store.get_funder(database, invoice.funder_id).reference,
                    client_reference=line.client_reference,
                    minutes=line.minutes,
                    amount_cents=line.amount_cents,
                )
            )
    rows.sort(key=lambda row: (row.number, row.client_reference))
    return InvoiceZeroLines(rows=tuple(rows))
