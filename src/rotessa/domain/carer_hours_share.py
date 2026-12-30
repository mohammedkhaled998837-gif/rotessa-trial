"""How much of the delivered care each carer actually did.

The pay concentration report says who takes the wage bill and the round size report says how
many visits make up a day. Neither says how much of the agency's care one carer delivers: a
carer doing a fifth of the hours is a carer whose holiday is a rota problem, and a carer doing
two percent is a carer the office is paying to keep available.

The hours are the minutes actually delivered, so a carer whose visits were cut short carries
less of the rota than their diary said, which is the honest reading of what was done.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerHours:
    """One carer's delivered care in the window."""

    carer_reference: str
    carer_name: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class CarerHoursShare:
    """A window's delivered care by carer, the largest first."""

    carers: tuple[CarerHours, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.carers)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.carers)

    def share_bp(self, carer: CarerHours) -> int:
        """The share of the window's delivered minutes this carer did, in basis points."""
        if self.minutes == 0:
            return 0
        return round(carer.minutes * 10_000 / self.minutes)


def carer_hours_share(database: Database, *, start: date, end: date) -> CarerHoursShare:
    """Each carer's delivered minutes and its share of the rota, the largest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0 or visit.carer_id is None:
            continue
        entry = counted.setdefault(visit.carer_id, [0, 0])
        entry[0] += 1
        entry[1] += delivered
    rows: list[CarerHours] = []
    for carer_id, (visits, minutes) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerHours(
                carer_reference=carer.reference,
                carer_name=carer.name,
                visits=visits,
                minutes=minutes,
            )
        )
    return CarerHoursShare(
        carers=tuple(sorted(rows, key=lambda row: (-row.minutes, row.carer_reference)))
    )
