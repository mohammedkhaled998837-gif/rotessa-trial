"""How long an incident stays open.

The incidents report lists the ones still open and the actions nobody has done. It cannot
say whether the office is closing them faster or slower than it used to, because a list of
what is open has no history in it. The month an incident happened in is that history.

A month is read as a cohort: the incidents that occurred in it, how many of them have been
closed by the day the report is read, and the days the closed ones took. Mixing a month's
arrivals with a month's closures would let a backlog in one month make another look slow.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ResponseMonth:
    """One month's incidents and how quickly they were closed."""

    month_start: date
    incidents: int
    closed: int
    closed_days: int

    @property
    def open(self) -> int:
        return self.incidents - self.closed

    @property
    def average_days(self) -> int:
        """The days a closed incident took, on average, in whole days."""
        if self.closed == 0:
            return 0
        return self.closed_days // self.closed


@dataclass(frozen=True, slots=True)
class ResponseTrend:
    """Every month in the window, earliest first, with the quiet months kept."""

    months: tuple[ResponseMonth, ...]

    @property
    def incidents(self) -> int:
        return sum(month.incidents for month in self.months)

    @property
    def open(self) -> int:
        return sum(month.open for month in self.months)


def incident_response(database: Database, *, start: date, end: date) -> ResponseTrend:
    """The incidents that occurred in the window, month by month, with their closure."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    months: dict[date, list[int]] = {}
    first = start.replace(day=1)
    while first <= end:
        months[first] = [0, 0, 0]
        first = (
            date(first.year + 1, 1, 1)
            if first.month == 12
            else date(first.year, first.month + 1, 1)
        )
    for incident in incident_store.between(database, start=start, end=end):
        entry = months.get(incident.occurred_on.replace(day=1))
        if entry is None:
            continue
        entry[0] += 1
        if incident.closed_on is not None:
            entry[1] += 1
            entry[2] += (incident.closed_on - incident.occurred_on).days
    return ResponseTrend(
        months=tuple(
            ResponseMonth(
                month_start=key, incidents=value[0], closed=value[1], closed_days=value[2]
            )
            for key, value in sorted(months.items())
        )
    )
