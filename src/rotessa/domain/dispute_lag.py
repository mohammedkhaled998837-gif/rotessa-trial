"""How long a funder's query takes to settle, and what it was worth while it sat there.

The dispute ageing report says how long the open ones have been open, and the outcomes report says
how a period's disputes ended. Neither says how long the ones that settled took, which is the figure
that decides whether a query is a conversation or a habit.

The lag runs from the day the funder opened the query to the day it was resolved. While it is open
the money is claimed and not owed, so a slow query is cash the agency has earned and cannot spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import median

from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import disputes as dispute_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SettledDispute:
    """One dispute that settled in the window, and how long it was open."""

    invoice_number: str
    amount_cents: int
    opened_on: date
    resolved_on: date
    outcome: str

    @property
    def days(self) -> int:
        """How long the funder held the query before it settled."""
        return max((self.resolved_on - self.opened_on).days, 0)


@dataclass(frozen=True, slots=True)
class DisputeLag:
    """Every dispute settled in the window, the slowest first."""

    rows: tuple[SettledDispute, ...]

    @property
    def median_days(self) -> int | None:
        """The middle wait across the disputes that settled."""
        if not self.rows:
            return None
        return round(median([row.days for row in self.rows]))

    @property
    def amount_cents(self) -> int:
        return sum(row.amount_cents for row in self.rows)

    def by_outcome(self) -> tuple[tuple[str, int, int], ...]:
        """The disputes settled each way, as (outcome, disputes, amount), the most money first."""
        counted: dict[str, list[int]] = {}
        for row in self.rows:
            running = counted.setdefault(row.outcome, [0, 0])
            running[0] += 1
            running[1] += row.amount_cents
        return tuple(
            sorted(
                ((outcome, values[0], values[1]) for outcome, values in counted.items()),
                key=lambda item: (-item[2], item[0]),
            )
        )


def dispute_lag(database: Database, *, start: date, end: date) -> DisputeLag:
    """How long each dispute settled in the window was open."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    numbers: dict[str, str] = {}
    rows: list[SettledDispute] = []
    for dispute in dispute_store.settled_between(database, start=start, end=end):
        number = numbers.get(dispute.invoice_id)
        if number is None:
            number = billing_store.get_invoice(database, dispute.invoice_id).number
            numbers[dispute.invoice_id] = number
        rows.append(
            SettledDispute(
                invoice_number=number,
                amount_cents=dispute.amount_cents,
                opened_on=dispute.opened_on,
                resolved_on=dispute.resolved_on or end,
                outcome=(dispute.outcome or "").strip() or "unspecified",
            )
        )
    return DisputeLag(rows=tuple(sorted(rows, key=lambda row: (-row.days, row.invoice_number))))
