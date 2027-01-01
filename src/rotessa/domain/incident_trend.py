"""How many incidents happen a month, and how many of them were serious.

The mix says what kinds of incident happen; the trend says whether it is getting worse. A
safeguarding review reads both, because a category that is steady in a month that was twice
as busy is a different story from one that doubled while the month stayed the same size.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import check_window, month_starts
from rotessa.specs.enums import IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class IncidentMonth:
    """One month's incidents, split by how serious they were."""

    month_start: date
    low: int
    medium: int
    high: int

    @property
    def incidents(self) -> int:
        return self.low + self.medium + self.high

    @property
    def high_bp(self) -> int:
        """The serious incidents as a share of the month's, in basis points."""
        if self.incidents == 0:
            return 0
        return (self.high * 10_000) // self.incidents


def incident_trend(database: Database, *, start: date, end: date) -> list[IncidentMonth]:
    """Every month in the window, earliest first, with the months nobody reported kept.

    A month with nothing in it is kept: a run of quiet months is what a review compares
    against, and a trend that drops them cannot show that something stopped.
    """
    check_window(start, end)
    counts: dict[date, list[int]] = {}
    for first in month_starts(start, end):
        counts[first] = [0, 0, 0]
    for incident in incident_store.between(database, start=start, end=end):
        month = incident.occurred_on.replace(day=1)
        entry = counts.get(month)
        if entry is None:
            continue
        if incident.severity is IncidentSeverity.HIGH:
            entry[2] += 1
        elif incident.severity is IncidentSeverity.MEDIUM:
            entry[1] += 1
        else:
            entry[0] += 1
    return [
        IncidentMonth(month_start=month, low=amounts[0], medium=amounts[1], high=amounts[2])
        for month, amounts in sorted(counts.items())
    ]
