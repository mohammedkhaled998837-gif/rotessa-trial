"""How the money actually arrives.

The collection reports say how much came in and how late; they do not say by what route.
An agency taking cheques is an agency with somebody driving to a bank, and a funder that
switched from transfer to card without telling anybody shows up here before it shows up in
the bank reconciliation.

The methods are read in the order the money prefers them, largest first, because the small
tail is what an office stops offering once it can see what it costs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MethodTake:
    """One way of paying, the payments that used it and what they came to."""

    method: str
    payments: int
    amount_cents: int


@dataclass(frozen=True, slots=True)
class MethodMix:
    """A window's receipts by method, largest first."""

    methods: tuple[MethodTake, ...]

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.methods)

    @property
    def payments(self) -> int:
        return sum(row.payments for row in self.methods)

    def share_bp(self, method: MethodTake) -> int:
        """The share of the window's receipts this method carried, in basis points."""
        if self.amount_cents == 0:
            return 0
        return round(method.amount_cents * 10_000 / self.amount_cents)


def payment_methods(database: Database, *, start: date, end: date) -> MethodMix:
    """The payments received in the window, by the way they were paid."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    return MethodMix(
        methods=tuple(
            MethodTake(
                method=str(row["method"]),
                payments=int(str(row["payments"])),
                amount_cents=int(str(row["amount"])),
            )
            for row in payment_store.by_method_between(database, start=start, end=end)
        )
    )
