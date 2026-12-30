"""How often medicine was refused, month by month.

The medication refusals report says which clients refused a dose in one window and the outcomes
report says what the answers were across the agency. Neither shows whether refusing is getting more
common: a month with two refusals out of sixty doses and a month with two out of six are the same
count and a different problem.

Every recorded dose is the denominator, so a month that recorded fewer doses cannot look better by
being quiet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome
from rotessa.store import medication as medication_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefusalMonth:
    """One month's recorded doses and the ones refused."""

    month_start: date
    doses: int
    refused: int
    withheld: int

    @property
    def refused_bp(self) -> int:
        """The share of the month's doses that were refused, in basis points."""
        if self.doses <= 0:
            return 0
        return round(self.refused * 10_000 / self.doses)


@dataclass(frozen=True, slots=True)
class RefusalTrend:
    """Every month with a recorded dose in it, earliest first."""

    rows: tuple[RefusalMonth, ...]

    @property
    def refused(self) -> int:
        return sum(row.refused for row in self.rows)

    @property
    def doses(self) -> int:
        return sum(row.doses for row in self.rows)

    @property
    def refused_bp(self) -> int:
        """The share of the window's doses that were refused, in basis points."""
        if self.doses <= 0:
            return 0
        return round(self.refused * 10_000 / self.doses)


def refusal_trend(database: Database, *, start: date, end: date) -> RefusalTrend:
    """How often a dose was refused in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[date, list[int]] = {}
    for event in medication_store.events_between(database, start=start, end=end):
        month = event.due_on.replace(day=1)
        running = counted.setdefault(month, [0, 0, 0])
        running[0] += 1
        if event.outcome is MedOutcome.REFUSED:
            running[1] += 1
        elif event.outcome is MedOutcome.WITHHELD:
            running[2] += 1
    rows = [
        RefusalMonth(month_start=month, doses=doses, refused=refused, withheld=withheld)
        for month, (doses, refused, withheld) in counted.items()
    ]
    return RefusalTrend(rows=tuple(sorted(rows, key=lambda row: row.month_start)))
