"""How much of each funder's billing is being argued about.

The dispute ageing report says how long the arguments have been open and the per-funder view
says who is holding the money. Neither says how much of a contract is in dispute: two thousand
pounds argued over a contract worth sixty is a query, and the same two thousand over a contract
worth eight thousand is a contract that may not survive its next review.

The disputed money is what is still open on the day the report is read, and the billing is what
was issued in the window, because those are the two figures the records carry. A funder with an
argument and no billing in the window has no share to give and is shown with a dash.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_views
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderDisputeShare:
    """One funder's open disputes against the billing issued in the window."""

    funder_reference: str
    disputes: int
    disputed_cents: int
    billed_cents: int

    @property
    def share_bp(self) -> int | None:
        """The disputed money as a share of the billing, or none if nothing was billed."""
        if self.billed_cents == 0:
            return None
        return round(self.disputed_cents * 10_000 / self.billed_cents)


@dataclass(frozen=True, slots=True)
class DisputeShare:
    """A window's open disputes by funder, the heaviest share first."""

    funders: tuple[FunderDisputeShare, ...]

    @property
    def disputed_cents(self) -> int:
        return sum(row.disputed_cents for row in self.funders)

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.funders)


def dispute_share(database: Database, *, start: date, end: date) -> DisputeShare:
    """Open disputes against billing, one funder at a time, the heaviest share first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    disputed = {
        row.funder_reference: (row.lines, row.amount_cents)
        for row in money_views.disputes_by_funder(database, as_of=end)
    }
    billed = dict(billing_store.billed_by_funder(database, start=start, end=end))
    rows = [
        FunderDisputeShare(
            funder_reference=reference,
            disputes=disputed.get(reference, (0, 0))[0],
            disputed_cents=disputed.get(reference, (0, 0))[1],
            billed_cents=billed.get(reference, 0),
        )
        for reference in sorted(set(disputed) | set(billed))
    ]
    return DisputeShare(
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
