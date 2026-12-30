"""What kinds of incident happen, and how serious they are.

An incidents report lists the ones still open and the actions running late, which is what
somebody acts on today. The mix is the other question a safeguarding review asks: is it
falls that keep happening, or medication, and are the serious ones a pattern or a one-off.
A category that grows month on month is a training question before it is a reportable one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import IncidentCategory, IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database

#: The categories in the order the report reads them, whatever the window held.
CATEGORIES = (
    IncidentCategory.FALL,
    IncidentCategory.MEDICATION,
    IncidentCategory.SAFEGUARDING,
    IncidentCategory.INJURY,
    IncidentCategory.OTHER,
)


@dataclass(frozen=True, slots=True)
class CategoryCount:
    """One category's incidents, split by how serious each was."""

    category: str
    low: int
    medium: int
    high: int

    @property
    def incidents(self) -> int:
        return self.low + self.medium + self.high


@dataclass(frozen=True, slots=True)
class IncidentMix:
    """A window's incidents by category and severity, the busiest category first."""

    categories: tuple[CategoryCount, ...]

    @property
    def incidents(self) -> int:
        return sum(row.incidents for row in self.categories)

    @property
    def high(self) -> int:
        return sum(row.high for row in self.categories)

    @property
    def high_bp(self) -> int:
        """The serious incidents as a share of all of them, in basis points."""
        if self.incidents == 0:
            return 0
        return (self.high * 10_000) // self.incidents


def incident_mix(database: Database, *, start: date, end: date) -> IncidentMix:
    """Every incident recorded in the window, counted by category and severity.

    A category with nothing in the window keeps a row: a run of quiet months is what a
    review is comparing against, and a table that only shows what happened cannot show
    that something stopped happening.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counts: dict[str, list[int]] = {str(category): [0, 0, 0] for category in CATEGORIES}
    for incident in incident_store.between(database, start=start, end=end):
        entry = counts.setdefault(str(incident.category), [0, 0, 0])
        if incident.severity is IncidentSeverity.HIGH:
            entry[2] += 1
        elif incident.severity is IncidentSeverity.MEDIUM:
            entry[1] += 1
        else:
            entry[0] += 1
    rows = tuple(
        CategoryCount(category=category, low=amounts[0], medium=amounts[1], high=amounts[2])
        for category, amounts in counts.items()
    )
    return IncidentMix(
        categories=tuple(sorted(rows, key=lambda row: (-row.incidents, row.category)))
    )
