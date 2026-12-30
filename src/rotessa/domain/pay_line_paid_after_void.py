"""The pay lines voided and still paid.

A voided line is one the agency withdrew: it should not be paid. A line that carries both a void
and a payment day says the money left the account anyway, and the pay report counts it while the
pay run does not.

A line counts when its period starts in the window, it carries a void, and it records a payment day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import pay_lines as pay_line_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PayLinePaidAfterVoid:
    """One withdrawn line the money still left for."""

    pay_line_id: str
    carer_reference: str
    period_start: date
    period_end: date
    amount_cents: int
    paid_on: date
    void_reason: str


@dataclass(frozen=True, slots=True)
class PayLinePaidAfterVoidReport:
    """Every such line."""

    rows: tuple[PayLinePaidAfterVoid, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def pay_line_paid_after_void(
    database: Database, *, start: date, end: date
) -> PayLinePaidAfterVoidReport:
    """Which voided lines were paid anyway."""
    rows = [
        PayLinePaidAfterVoid(
            pay_line_id=str(row["pay_line_id"]),
            carer_reference=str(row["carer_reference"]),
            period_start=date.fromisoformat(str(row["period_start"])),
            period_end=date.fromisoformat(str(row["period_end"])),
            amount_cents=int(row["amount"]),
            paid_on=date.fromisoformat(str(row["paid_on"])),
            void_reason=str(row["void_reason"] or ""),
        )
        for row in pay_line_store.paid_after_being_voided(database, start=start, end=end)
    ]
    return PayLinePaidAfterVoidReport(rows=tuple(rows))
