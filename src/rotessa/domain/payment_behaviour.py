"""Whether a funder pays before the due date, on it, or after it.

Days to pay is one number per funder, and a number that averages a funder who pays half
their invoices a month early with one who pays the other half a month late. The behaviour
is the shape behind that average: how many invoices came in early, how many landed on the
due date, and how many were chased. It is read per funder because it is a contract
conversation, and it is counted on the day the last payment arrived.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import payments as payment_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderBehaviour:
    """One funder's settled invoices, split by when they paid them."""

    funder_reference: str
    settled: int
    early: int
    on_time: int
    late: int
    days_total: int

    @property
    def average_days(self) -> int:
        """Days either side of the due date, averaged and rounded down, negative if early."""
        if self.settled == 0:
            return 0
        return self.days_total // self.settled

    @property
    def late_bp(self) -> int:
        """The share of the funder's invoices that came in late, in basis points."""
        if self.settled == 0:
            return 0
        return (self.late * 10_000) // self.settled


def payment_behaviour(database: Database, *, start: date, end: date) -> list[FunderBehaviour]:
    """Every funder whose invoices issued in the window were paid off, the latest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[str, list[int]] = {}
    for row in payment_store.settled_with_due(database, start=start, end=end):
        due_on = coerce.day(str(row["due_on"]), column="invoices.due_on")
        paid_on = coerce.day(str(row["paid_on"]), column="payments.received_on")
        days = (paid_on - due_on).days
        entry = totals.setdefault(str(row["funder"]), [0, 0, 0, 0, 0])
        entry[0] += 1
        if days < 0:
            entry[1] += 1
        elif days == 0:
            entry[2] += 1
        else:
            entry[3] += 1
        entry[4] += days
    return sorted(
        (
            FunderBehaviour(
                funder_reference=reference,
                settled=counts[0],
                early=counts[1],
                on_time=counts[2],
                late=counts[3],
                days_total=counts[4],
            )
            for reference, counts in totals.items()
        ),
        key=lambda row: (-row.late_bp, row.funder_reference),
    )
