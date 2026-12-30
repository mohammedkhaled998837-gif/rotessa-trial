"""Which day of the week incidents happen on, and how serious they are.

The trend says whether incidents are climbing and the mix says what they were. Neither
says when, and the day is what a service can staff against: a weekend with the same
incidents as a weekday is a weekend with thinner cover, and a serious incident on a Sunday
is the one a review asks about first.

The day is the day the incident happened, not the day it was written up. A Monday morning
spent recording what happened over the weekend belongs to the weekend.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database

#: The weekdays in the order a rota reads them, Monday first.
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True, slots=True)
class WeekdayIncidents:
    """One weekday's incidents, split by how serious they were."""

    weekday: str
    low: int
    medium: int
    high: int

    @property
    def incidents(self) -> int:
        return self.low + self.medium + self.high

    @property
    def high_bp(self) -> int:
        """The serious incidents as a share of the day's, in basis points."""
        if self.incidents == 0:
            return 0
        return (self.high * 10_000) // self.incidents


@dataclass(frozen=True, slots=True)
class WeekdayIncidentReport:
    """A window's incidents, Monday first, with the quiet days kept."""

    days: tuple[WeekdayIncidents, ...]

    @property
    def incidents(self) -> int:
        return sum(day.incidents for day in self.days)

    @property
    def high(self) -> int:
        return sum(day.high for day in self.days)


def incident_weekday(database: Database, *, start: date, end: date) -> WeekdayIncidentReport:
    """The incidents in the window, counted on the day they happened."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counts = {severity: [0] * 7 for severity in IncidentSeverity}
    for incident in incident_store.between(database, start=start, end=end):
        counts[incident.severity][incident.occurred_on.weekday()] += 1
    return WeekdayIncidentReport(
        days=tuple(
            WeekdayIncidents(
                weekday=name,
                low=counts[IncidentSeverity.LOW][index],
                medium=counts[IncidentSeverity.MEDIUM][index],
                high=counts[IncidentSeverity.HIGH][index],
            )
            for index, name in enumerate(WEEKDAYS)
        )
    )
