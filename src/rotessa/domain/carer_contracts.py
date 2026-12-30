"""What each carer is contracted for against the hours the rota actually gave them.

A carer's contract is minutes a week, and the rota is the only thing that decides whether
those minutes happen. Nothing else compares the two: a pay report says what the runs came
to, a utilisation report measures the care against the funder's cap, and neither notices
the carer who is four hours short of their contract every week or the one the office keeps
asking to do an extra round.

Weeks are counted by the Monday they start on, so a window of three weeks is three weeks
however the dates fall, and the comparison is an average week rather than a total: a carer
rostered heavily in one week of four is not over their contract.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.domain.timeframe import week_bounds
from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which the visit took up the carer's diary, which is what the rota gave.
ROSTERED_STATES = (
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


@dataclass(frozen=True, slots=True)
class CarerContract:
    """One carer's contracted week against the week the rota gave them."""

    carer_reference: str
    carer_name: str
    weeks: int
    contracted_minutes: int
    rostered_minutes: int

    @property
    def difference_minutes(self) -> int:
        """The average week less the contract: negative is short, positive is over."""
        return self.rostered_minutes - self.contracted_minutes

    @property
    def short(self) -> bool:
        return self.difference_minutes < 0


@dataclass(frozen=True, slots=True)
class ContractReport:
    """Every carer's contract in the window, the largest shortfall first."""

    weeks: int
    carers: tuple[CarerContract, ...]

    @property
    def short_minutes(self) -> int:
        """The minutes a week the whole team is short of its contracts by."""
        return sum(-row.difference_minutes for row in self.carers if row.short)


def carer_contracts(database: Database, *, start: date, end: date) -> ContractReport:
    """The average rostered week against the contract, for every active carer.

    A carer the rota gave nothing still keeps their row: an empty week is the largest
    shortfall there is, and a report that drops it hides the person it matters for.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    weeks = _weeks_in(start, end)
    rostered: dict[str, int] = {}
    for visit in visit_store.between(database, start=start, end=end, states=ROSTERED_STATES):
        if visit.carer_id is None:
            continue
        rostered[visit.carer_id] = rostered.get(visit.carer_id, 0) + visit.duration_minutes
    rows: list[CarerContract] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        rows.append(
            CarerContract(
                carer_reference=carer.reference,
                carer_name=carer.name,
                weeks=weeks,
                contracted_minutes=carer.contracted_minutes_per_week,
                rostered_minutes=rostered.get(carer.id, 0) // weeks,
            )
        )
    return ContractReport(
        weeks=weeks,
        carers=tuple(sorted(rows, key=lambda row: (row.difference_minutes, row.carer_reference))),
    )


def _weeks_in(start: date, end: date) -> int:
    """How many Mondays the window touches, which is how many weeks it is measured over."""
    monday = week_bounds(start)[0]
    count = 0
    while monday <= end:
        count += 1
        monday += timedelta(days=7)
    return max(count, 1)
