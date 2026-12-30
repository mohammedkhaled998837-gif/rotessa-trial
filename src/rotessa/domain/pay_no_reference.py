"""The pay runs marked paid with nothing to match them to the bank.

Recording a pay run as paid is the claim that the money left the account. A run marked paid with no
reference is a claim nobody can check later: the bank line has no partner in the file, so a
reconciliation has to be rebuilt from memory, and a carer who says they were never paid cannot be
answered either way.

A line counts when it is marked paid and carries no reference.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnreferencedPayment:
    """One paid line nobody can match to a payment."""

    carer_reference: str
    carer_name: str
    period_start: date
    period_end: date
    paid_on: date
    amount_cents: int

    @property
    def period(self) -> str:
        return f"{self.period_start.isoformat()}..{self.period_end.isoformat()}"


@dataclass(frozen=True, slots=True)
class PayNoReference:
    """Every paid line with no reference, the oldest payment first."""

    rows: tuple[UnreferencedPayment, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)


def pay_no_reference(database: Database) -> PayNoReference:
    """Which paid lines carry no payment reference."""
    rows: list[UnreferencedPayment] = []
    for line in pay_store.paid_without_reference(database):
        carer = carer_store.get(database, line.carer_id)
        paid_on = line.paid_on
        if paid_on is None:
            continue
        rows.append(
            UnreferencedPayment(
                carer_reference=carer.reference,
                carer_name=carer.name,
                period_start=line.period_start,
                period_end=line.period_end,
                paid_on=paid_on,
                amount_cents=line.amount_cents,
            )
        )
    rows.sort(key=lambda row: (row.paid_on, row.carer_reference))
    return PayNoReference(rows=tuple(rows))
