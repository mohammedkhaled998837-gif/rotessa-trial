"""How many visits make up a carer's day, and how much of a day that is.

A utilisation report says how many minutes a carer delivered; it does not say whether they
came in one long block or six short ones. Six visits is six doorsteps, six sets of notes and
five journeys, and it is the number a coordinator can actually move: a round of two visits a
day is a different job from a round of six, at the same hours.

A working day is a day the carer had at least one visit on, and the round is the visits on
it. Days the carer was not working are not counted as empty rounds.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which the visit was somebody's to work.
WORKED_STATES = ("assigned", "in_progress", "completed", "missed")


@dataclass(frozen=True, slots=True)
class CarerRound:
    """One carer's working days, the visits on them, and the minutes they came to."""

    carer_reference: str
    days: int
    visits: int
    minutes: int

    @property
    def visits_a_day(self) -> int:
        """The visits a working day holds, rounded down, which is what a round is."""
        if self.days == 0:
            return 0
        return self.visits // self.days

    @property
    def minutes_a_visit(self) -> int:
        """The minutes an average visit came to, which is how long each doorstep is."""
        if self.visits == 0:
            return 0
        return self.minutes // self.visits


def round_size(database: Database, *, start: date, end: date) -> list[CarerRound]:
    """Every carer who worked in the window, the fullest round first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days: dict[str, set[date]] = {}
    visits: dict[str, int] = {}
    minutes: dict[str, int] = {}
    for visit in visit_store.between(database, start=start, end=end):
        if visit.carer_id is None or visit.state.value not in WORKED_STATES:
            continue
        days.setdefault(visit.carer_id, set()).add(visit.visit_date)
        visits[visit.carer_id] = visits.get(visit.carer_id, 0) + 1
        minutes[visit.carer_id] = minutes.get(visit.carer_id, 0) + (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else visit.duration_minutes
        )
    rows = []
    for carer_id, worked in days.items():
        carer = carer_store.get(database, carer_id)
        rows.append(
            CarerRound(
                carer_reference=carer.reference,
                days=len(worked),
                visits=visits[carer_id],
                minutes=minutes[carer_id],
            )
        )
    return sorted(rows, key=lambda row: (-row.visits_a_day, row.carer_reference))
