"""The paid time between one visit and the next, priced.

The gaps report says how much of a carer's day is spent between visits rather than in one,
and the carer cost report divides pay by delivered care. Neither says what the gaps cost: a
carer is paid from the first visit of the day to the last, and the minutes in between are
travel and waiting the agency pays for and bills nobody for.

The gap is read from the booked windows, because that is what the rota pays for, and priced
at the carer's own rate. A carer whose round is one long run costs less than one whose day is
four short visits across town, and this is the report that shows it in money.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from rotessa.domain.day_rates import DayRates
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which the visit was somebody's to work, so its window counts as their day.
WORKED_STATES = (
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


@dataclass(frozen=True, slots=True)
class CarerTravel:
    """One carer's days, visits and the paid minutes between them."""

    carer_reference: str
    carer_name: str
    days: int
    visits: int
    gap_minutes: int
    cost_cents: int

    @property
    def gap_a_day_minutes(self) -> int:
        if self.days == 0:
            return 0
        return self.gap_minutes // self.days


@dataclass(frozen=True, slots=True)
class TravelCostReport:
    """A window's paid gaps, the carer it cost the most for first."""

    carers: tuple[CarerTravel, ...]

    @property
    def gap_minutes(self) -> int:
        return sum(row.gap_minutes for row in self.carers)

    @property
    def cost_cents(self) -> int:
        return sum(row.cost_cents for row in self.carers)


def travel_cost(database: Database, *, start: date, end: date) -> TravelCostReport:
    """The minutes between visits in the window, priced at each carer's rate."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days: dict[tuple[str, date], list[tuple[int, int]]] = {}
    for visit in visit_store.between(database, start=start, end=end, states=WORKED_STATES):
        if visit.carer_id is None:
            continue
        days.setdefault((visit.carer_id, visit.visit_date), []).append(
            (visit.window_start_minute, visit.window_end_minute)
        )
    rates = DayRates(database)
    counted: dict[str, list[int]] = {}
    for (carer_id, day_on), windows in days.items():
        entry = counted.setdefault(carer_id, [0, 0, 0, 0])
        between = 0
        entry[0] += 1
        entry[1] += len(windows)
        for (_, ends_at), (starts_at, _) in pairwise(sorted(windows)):
            between += max(starts_at - ends_at, 0)
        entry[2] += between
        entry[3] += between * rates.pay(carer_id, day_on)
    rows: list[CarerTravel] = []
    for carer_id, (worked, visits, gap, cost) in counted.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerTravel(
                carer_reference=carer.reference,
                carer_name=carer.name,
                days=worked,
                visits=visits,
                gap_minutes=gap,
                cost_cents=round_half_away(cost, 60),
            )
        )
    return TravelCostReport(
        carers=tuple(sorted(rows, key=lambda row: (-row.cost_cents, row.carer_reference)))
    )
