"""The visits that were put on the rota twice.

Two visits for the same client at the same time on the same day is care that was put on twice: a
plan generated it and somebody added it by hand, or the generator ran twice. Both of them go to a
carer, both of them are delivered if the carer turns up, and both of them are billed.

A group counts when more than one visit that is not cancelled covers the same client, day and
window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RepeatedVisit:
    """One client-day-window claimed by more than one visit."""

    client_reference: str
    visit_date: date
    start_minute: int
    end_minute: int
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class VisitDuplicate:
    """Every such group, the earliest first."""

    rows: tuple[RepeatedVisit, ...]

    @property
    def groups(self) -> int:
        return len(self.rows)

    @property
    def extra_visits(self) -> int:
        return sum(row.visits - 1 for row in self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def visit_duplicate(database: Database, *, start: date, end: date) -> VisitDuplicate:
    """Which client-day-windows more than one live visit claims."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        RepeatedVisit(
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            start_minute=int(str(row["start_minute"])),
            end_minute=int(str(row["end_minute"])),
            visits=int(str(row["visits"])),
            minutes=int(str(row["minutes"])),
        )
        for row in visit_store.repeated_visits(database, start=start, end=end)
    ]
    return VisitDuplicate(rows=tuple(rows))
