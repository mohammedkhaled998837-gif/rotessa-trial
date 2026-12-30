"""How much of the delivered care each contract carries.

The concentration report says how much of the billing one funder carries, which is the money
question. The rota question is the same shape and a different number: a funder whose clients
take a third of the delivered hours takes a third of the carers with them when the contract
ends, and the billing share does not say that when the contract pays well.

The hours are the minutes actually delivered to that funder's clients in the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderHours:
    """One funder's delivered care in the window."""

    funder_reference: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class FunderHoursShare:
    """A window's delivered care by funder, the largest first."""

    funders: tuple[FunderHours, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.funders)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.funders)

    def share_bp(self, funder: FunderHours) -> int:
        """The share of the window's delivered minutes this funder took, in basis points."""
        if self.minutes == 0:
            return 0
        return round(funder.minutes * 10_000 / self.minutes)


def funder_hours_share(database: Database, *, start: date, end: date) -> FunderHoursShare:
    """Each funder's delivered minutes and its share of the rota, the largest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    funders: dict[str, str] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        reference = funders.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            reference = party_store.get_funder(database, client.funder_id).reference
            funders[visit.client_id] = reference
        entry = counted.setdefault(reference, [0, 0])
        entry[0] += 1
        entry[1] += delivered
    return FunderHoursShare(
        funders=tuple(
            sorted(
                (
                    FunderHours(funder_reference=reference, visits=values[0], minutes=values[1])
                    for reference, values in counted.items()
                ),
                key=lambda row: (-row.minutes, row.funder_reference),
            )
        )
    )
