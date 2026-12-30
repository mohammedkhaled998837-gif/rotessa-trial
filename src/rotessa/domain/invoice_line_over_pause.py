"""The invoice lines that bill a client whose care was paused during the period.

A pause is the client telling the agency not to come. An invoice that bills the whole period for
that client charges a funder for days nobody was allowed in, and the pause is the one record that
says so.

A line counts when its invoice period starts in the window, the invoice is not void, and a pause
for that client overlaps the period.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LineOverPause:
    """One billed line for a client who was paused."""

    line_id: str
    number: str
    funder_reference: str
    client_reference: str
    minutes: int
    starts_on: date
    ends_on: date
    period_start: date
    period_end: date


@dataclass(frozen=True, slots=True)
class LineOverPauseReport:
    """Every such line."""

    rows: tuple[LineOverPause, ...]

    @property
    def lines(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def invoice_line_over_pause(database: Database, *, start: date, end: date) -> LineOverPauseReport:
    """Which invoice lines bill a paused client."""
    rows = [
        LineOverPause(
            line_id=str(row["line_id"]),
            number=str(row["number"]),
            funder_reference=str(row["funder"]),
            client_reference=str(row["client_reference"]),
            minutes=int(row["minutes"]),
            starts_on=date.fromisoformat(str(row["starts_on"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            period_start=date.fromisoformat(str(row["period_start"])),
            period_end=date.fromisoformat(str(row["period_end"])),
        )
        for row in billing_reports.lines_for_paused_clients(database, start=start, end=end)
    ]
    return LineOverPauseReport(rows=tuple(rows))
