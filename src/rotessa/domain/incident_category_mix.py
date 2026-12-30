"""What kind of incident each month held, and which kind carried it.

The incident list shows what happened and the severity report says how serious the month was.
Neither says what kind: falls and medication errors are both incidents in a count, and a month whose
medication errors doubled is a month to look at the round, not at the floors.

An incident is read against the month it happened in, and a category is counted with the clients
it touched, so one client with four incidents is not read as four clients.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import incidents as incident_store
from rotessa.store.database import Database
from rotessa.store.records import Incident


@dataclass(frozen=True, slots=True)
class CategoryMonth:
    """One month of incidents by kind."""

    month_start: date
    incidents: int
    clients: int
    categories: tuple[tuple[str, int], ...]

    @property
    def worst_category(self) -> str | None:
        """The kind that carried the month, or None for a quiet month."""
        if not self.categories:
            return None
        return sorted(self.categories, key=lambda pair: (-pair[1], pair[0]))[0][0]


@dataclass(frozen=True, slots=True)
class IncidentCategoryMix:
    """The months of the window."""

    months: tuple[CategoryMonth, ...]

    @property
    def incidents(self) -> int:
        return sum(month.incidents for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def incident_category_mix(database: Database, *, start: date, end: date) -> IncidentCategoryMix:
    """What kind of incident each month of the window held."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[Incident] = incident_store.between(database, start=start, end=end)

    months: list[CategoryMonth] = []
    for month in _span(start, end):
        held = [record for record in records if _month_start(record.occurred_on) == month]
        counts: dict[str, int] = {}
        for record in held:
            key = str(record.category)
            counts[key] = counts.get(key, 0) + 1
        months.append(
            CategoryMonth(
                month_start=month,
                incidents=len(held),
                clients=len({record.client_id for record in held}),
                categories=tuple(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))),
            )
        )
    return IncidentCategoryMix(months=tuple(months))
