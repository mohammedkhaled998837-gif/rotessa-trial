"""The visits that fall inside a pause on the client's care.

A pause is the client's care being suspended: hospital, a holiday, a family stay. A visit that falls
inside one is care nobody wanted on that day. It still goes to a carer, it is still delivered if the
carer turns up at a door nobody answers, and it is still billed unless somebody catches it.

A visit counts when it falls in the window, it is not cancelled, and its day is inside a pause on
that client.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitDuringPause:
    """One visit scheduled while the client's care was suspended."""

    visit_id: str
    client_reference: str
    visit_date: date
    minutes: int
    pause_start: date
    pause_end: date
    reason: str


@dataclass(frozen=True, slots=True)
class VisitDuringPauseReport:
    """Every such visit, the earliest first."""

    rows: tuple[VisitDuringPause, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_during_pause(database: Database, *, start: date, end: date) -> VisitDuringPauseReport:
    """Which visits in the window fall inside a pause."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitDuringPause(
            visit_id=str(row["visit_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            minutes=int(str(row["minutes"])),
            pause_start=date.fromisoformat(str(row["pause_start"])),
            pause_end=date.fromisoformat(str(row["pause_end"])),
            reason=str(row["reason"]),
        )
        for row in visit_store.on_client_pauses(database, start=start, end=end)
    ]
    rows.sort(key=lambda row: (row.visit_date, row.client_reference, row.visit_id))
    return VisitDuringPauseReport(rows=tuple(rows))
