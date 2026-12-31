"""How much of each funder's billing they are holding back.

The retention report says what the funders are keeping and the per-funder view says who is
keeping it. Neither says how much of a contract is being held: ten percent of a large contract
is a cash-flow problem the agency can plan for, and ten percent of a small one is the whole
margin gone until the money is released.

The money held is what is still retained on the day the report is read and the billing is what
was issued in the window, because those are the two figures the records carry. Retention is taken
on the charges before tax, so the billing beside it is without tax as well. A funder who
retained nothing in the window keeps their row with a zero, which is the answer a review wants
from them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.errors import InputError
from rotessa.store import net_billing
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderRetention:
    """One funder's held-back money against the billing issued in the window."""

    funder_reference: str
    retained_cents: int
    billed_cents: int

    @property
    def share_bp(self) -> int | None:
        """The retained money as a share of the billing, or none if nothing was billed."""
        if self.billed_cents == 0:
            return None
        return round(self.retained_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class RetentionShare:
    """A window's retention by funder, the heaviest share first."""

    funders: tuple[FunderRetention, ...]

    @property
    def retained_cents(self) -> int:
        return sum(row.retained_cents for row in self.funders)

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.funders)


def retention_share(database: Database, *, start: date, end: date) -> RetentionShare:
    """Retention against billing, one funder at a time, the heaviest share first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    retained = {
        row.funder_reference: row.amount_cents
        for row in money_views.retention_by_funder(database, as_of=end)
    }
    billed = net_billing.net_by_funder(database, start=start, end=end)
    rows = [
        FunderRetention(
            funder_reference=reference,
            retained_cents=retained.get(reference, 0),
            billed_cents=billed.get(reference, 0),
        )
        for reference in sorted(set(retained) | set(billed))
    ]
    return RetentionShare(
        funders=tuple(
            sorted(
                rows,
                key=lambda row: (
                    -1 if row.share_bp is None else -row.share_bp,
                    row.funder_reference,
                ),
            )
        )
    )
