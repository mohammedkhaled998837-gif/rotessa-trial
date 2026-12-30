"""The visits whose minutes are not the length of their own window.

A visit carries the window the carer was told and the minutes it is worth. The rota reads the
window, the pay run and the invoice read the minutes. A record where the two disagree pays for an
hour the carer was booked for forty-five minutes of, or bills a visit that ran twice as long as the
diary says.

A visit counts when it falls in the window, it is not cancelled, and its minutes differ from the
length of its window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as client_store
from rotessa.store import visit_reports as visit_reports
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitDurationMismatch:
    """One visit whose minutes and window disagree."""

    visit_id: str
    client_reference: str
    visit_date: date
    start_minute: int
    end_minute: int
    minutes: int

    @property
    def window_minutes(self) -> int:
        return self.end_minute - self.start_minute

    @property
    def difference(self) -> int:
        return self.minutes - self.window_minutes


@dataclass(frozen=True, slots=True)
class VisitDurationMismatchReport:
    """Every such visit, the earliest first."""

    rows: tuple[VisitDurationMismatch, ...]
    rostered: int

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.difference for row in self.rows)


def visit_duration_mismatch(
    database: Database, *, start: date, end: date
) -> VisitDurationMismatchReport:
    """Which visits in the window carry minutes their window does not support."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        VisitDurationMismatch(
            visit_id=str(row["visit_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            visit_date=date.fromisoformat(str(row["visit_date"])),
            start_minute=int(str(row["start_minute"])),
            end_minute=int(str(row["end_minute"])),
            minutes=int(str(row["minutes"])),
        )
        for row in visit_reports.duration_disagrees_with_the_window(database, start=start, end=end)
    ]
    rostered = len(visit_store.between(database, start=start, end=end))
    return VisitDurationMismatchReport(rows=tuple(rows), rostered=rostered)
