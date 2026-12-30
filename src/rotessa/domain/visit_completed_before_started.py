"""The visits completed before they started.

A visit starts when the carer arrives and is completed when they leave. A record whose completion
is before its start says the carer left before they arrived, and every length worked out from the
two is a negative number of minutes.

A visit counts when it falls in the window, both timestamps are set, and the completion is before
the start.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from rotessa.store import visit_reports
from rotessa.store.coerce import instant
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitCompletedBeforeStarted:
    """One visit whose end came before its beginning."""

    visit_id: str
    client_reference: str
    visit_date: date
    started_at: datetime
    completed_at: datetime

    @property
    def minutes_backwards(self) -> int:
        return int((self.started_at - self.completed_at).total_seconds() // 60)


@dataclass(frozen=True, slots=True)
class VisitCompletedBeforeStartedReport:
    """Every such visit, by day."""

    rows: tuple[VisitCompletedBeforeStarted, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def visit_completed_before_started(
    database: Database, *, start: date, end: date
) -> VisitCompletedBeforeStartedReport:
    """Which visits are completed before they started."""
    rows = [
        VisitCompletedBeforeStarted(
            visit_id=str(row["visit_id"]),
            client_reference=str(row["client_reference"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            started_at=instant(row["started_at"], column="started_at"),
            completed_at=instant(row["completed_at"], column="completed_at"),
        )
        for row in visit_reports.completed_before_started(database, start=start, end=end)
    ]
    return VisitCompletedBeforeStartedReport(rows=tuple(rows))
