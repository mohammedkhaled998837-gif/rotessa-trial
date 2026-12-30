"""How much of the care given is beyond the funder's cap, as a share.

The unfunded reports count the minutes and the priced version says what they were worth. The
share is what a contract review compares: forty minutes a month over a cap of two thousand is
a rounding of the rota, and forty over a cap of two hundred is a contract that is the wrong
shape, and the same forty minutes reads as both without the denominator.

The unfunded minutes are the ones the invoice lines say the cap did not cover and the delivered
minutes are the care actually delivered to that funder's clients in the window, so the two are
read from the same period. A funder with no delivered care in the window has no share to give.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_groups
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderUnfundedShare:
    """One funder's unfunded minutes against the care delivered to its clients."""

    funder_reference: str
    unfunded_minutes: int
    delivered_minutes: int

    @property
    def share_bp(self) -> int | None:
        """The unfunded minutes as a share of the delivered ones, or none if nothing ran."""
        if self.delivered_minutes == 0:
            return None
        return round(self.unfunded_minutes * 10_000 / self.delivered_minutes)


@dataclass(frozen=True, slots=True)
class UnfundedShare:
    """A window's unfunded care by funder, the heaviest share first."""

    funders: tuple[FunderUnfundedShare, ...]

    @property
    def unfunded_minutes(self) -> int:
        return sum(row.unfunded_minutes for row in self.funders)

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.funders)


def unfunded_share(database: Database, *, start: date, end: date) -> UnfundedShare:
    """Unfunded minutes against delivered minutes, one funder at a time."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    unfunded: dict[str, int] = {}
    for line in money_groups.unfunded_lines(database, start=start, end=end):
        unfunded[line.funder_reference] = unfunded.get(line.funder_reference, 0) + line.minutes
    delivered: dict[str, int] = {}
    funders: dict[str, str] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        reference = funders.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            reference = party_store.get_funder(database, client.funder_id).reference
            funders[visit.client_id] = reference
        delivered[reference] = delivered.get(reference, 0) + (visit.minutes_delivered or 0)
    rows = [
        FunderUnfundedShare(
            funder_reference=reference,
            unfunded_minutes=unfunded.get(reference, 0),
            delivered_minutes=delivered.get(reference, 0),
        )
        for reference in sorted(set(unfunded) | set(delivered))
    ]
    return UnfundedShare(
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
