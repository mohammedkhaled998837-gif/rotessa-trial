"""How close each funder is to the arrears it has agreed to.

A funder's contract carries a figure it may owe before a new invoice is refused. The refusal
happens when somebody tries to bill, which is the worst moment to find out: the work is done and
the period is closed.

This reads the same ageing rows the refusal reads, so the two cannot disagree about what is late,
and puts them against each limit. The answer is how much room is left, and which contracts have
none.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing as billing_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

#: Every contract is read, because a contract with no limit is part of the picture.
FUNDER_LIMIT = 1000


@dataclass(frozen=True, slots=True)
class FunderArrears:
    """One contract's agreed arrears, what is overdue against it and what room is left."""

    funder_reference: str
    funder_name: str
    arrears_limit_cents: int
    overdue_cents: int

    @property
    def headroom_cents(self) -> int | None:
        """What may still fall overdue before a new invoice is refused, or None for no limit."""
        if self.arrears_limit_cents <= 0:
            return None
        return self.arrears_limit_cents - self.overdue_cents

    @property
    def at_limit(self) -> bool:
        """Whether a new invoice for this contract would be refused today."""
        headroom = self.headroom_cents
        return headroom is not None and headroom <= 0


@dataclass(frozen=True, slots=True)
class ArrearsHeadroom:
    """Every contract, the ones with no room first."""

    as_of: date
    rows: tuple[FunderArrears, ...]

    @property
    def blocked(self) -> tuple[FunderArrears, ...]:
        """The contracts whose next invoice would be refused."""
        return tuple(row for row in self.rows if row.at_limit)

    @property
    def overdue_cents(self) -> int:
        return sum(row.overdue_cents for row in self.rows)


def arrears_headroom(database: Database, *, as_of: date) -> ArrearsHeadroom:
    """Each contract's overdue balance against the arrears it has agreed to."""
    overdue: dict[str, int] = {}
    for invoice in billing_store.ageing(database, as_of=as_of):
        overdue[invoice.funder_reference] = (
            overdue.get(invoice.funder_reference, 0) + invoice.due_cents
        )
    rows = [
        FunderArrears(
            funder_reference=funder.reference,
            funder_name=funder.name,
            arrears_limit_cents=funder.arrears_limit_cents,
            overdue_cents=overdue.get(funder.reference, 0),
        )
        for funder in party_store.list_funders(database)
    ]
    return ArrearsHeadroom(as_of=as_of, rows=tuple(sorted(rows, key=_no_room_first)))


def _no_room_first(row: FunderArrears) -> tuple[bool, int, str]:
    """The contract with no room first, then the tightest, and the unlimited ones after them."""
    headroom = row.headroom_cents
    return (headroom is None, 0 if headroom is None else headroom, row.funder_reference)
