"""The time between one visit and the next in a carer's day.

A utilisation report counts the minutes delivered and a unit cost divides the pay by them;
neither says how much of a carer's day was spent between visits rather than in one. That
gap is the travel and the waiting, it is paid for, and it is the difference between a rota
that fits a round together and one that sends a carer across town twice.

The gap is read from the booked windows rather than from the clock, so a day that ran late
does not invent travel that never happened: what the rota asked for is what the rota pays
for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which the visit was somebody's to work, so its window counts as their day.
WORKED_STATES = ("assigned", "in_progress", "completed", "missed")


@dataclass(frozen=True, slots=True)
class CarerGaps:
    """One carer's working days in the window, and the time between their visits."""

    carer_reference: str
    days: int
    visits: int
    gap_minutes: int

    @property
    def average_gap_minutes(self) -> int:
        """The time between visits on a working day, on average, in whole minutes."""
        if self.days == 0:
            return 0
        return self.gap_minutes // self.days


@dataclass(frozen=True, slots=True)
class GapReport:
    """A window's gaps between visits, the carer with the most time between visits first."""

    carers: tuple[CarerGaps, ...]

    @property
    def gap_minutes(self) -> int:
        return sum(row.gap_minutes for row in self.carers)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.carers)


def visit_gaps(database: Database, *, start: date, end: date) -> GapReport:
    """Every carer's working days in the window, with the minutes between their visits."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days: dict[tuple[str, date], list[tuple[int, int]]] = {}
    for visit in visit_store.between(database, start=start, end=end):
        if visit.carer_id is None or visit.state.value not in WORKED_STATES:
            continue
        days.setdefault((visit.carer_id, visit.visit_date), []).append(
            (visit.window_start_minute, visit.window_end_minute)
        )
    totals: dict[str, list[int]] = {}
    for (carer_id, _), windows in days.items():
        entry = totals.setdefault(carer_id, [0, 0, 0])
        entry[0] += 1
        entry[1] += len(windows)
        ordered = sorted(windows)
        for (_, ends_at), (starts_at, _) in pairwise(ordered):
            entry[2] += max(starts_at - ends_at, 0)
    rows = []
    for carer_id, counts in totals.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerGaps(
                carer_reference=carer.reference,
                days=counts[0],
                visits=counts[1],
                gap_minutes=counts[2],
            )
        )
    return GapReport(
        carers=tuple(sorted(rows, key=lambda row: (-row.average_gap_minutes, row.carer_reference)))
    )
