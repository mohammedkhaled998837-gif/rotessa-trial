"""The invoices credited beyond what they asked for.

A credit concedes part of an invoice. Conceding more than the invoice asks for gives away money the
funder never owed: the credit report counts it as a concession, and the invoice settles below zero.

An invoice counts when a credit against it was issued in the window, it is not void, and the credits
add up to more than its total.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import credits as credit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CreditOverTotal:
    """One invoice credited past its own total."""

    invoice_id: str
    number: str
    funder_reference: str
    total_cents: int
    credited_cents: int

    @property
    def excess_cents(self) -> int:
        return self.credited_cents - self.total_cents


@dataclass(frozen=True, slots=True)
class CreditOverTotalReport:
    """Every such invoice."""

    rows: tuple[CreditOverTotal, ...]

    @property
    def invoices(self) -> int:
        return len(self.rows)

    @property
    def excess_cents(self) -> int:
        return sum(row.excess_cents for row in self.rows)


def credit_over_total(database: Database, *, start: date, end: date) -> CreditOverTotalReport:
    """Which invoices were credited past their total."""
    rows = [
        CreditOverTotal(
            invoice_id=str(row["invoice_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            total_cents=int(row["total"]),
            credited_cents=int(row["credited"]),
        )
        for row in credit_store.over_the_invoice_total(database, start=start, end=end)
    ]
    return CreditOverTotalReport(rows=tuple(rows))
