"""Find funded care delivered on a day inside a client pause."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.invoice_history_rates import legacy_days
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
    rows = []
    for row in billing_reports.lines_for_paused_clients(database, start=start, end=end):
        first = date.fromisoformat(row["period_start"])
        starts_on = date.fromisoformat(row["starts_on"])
        ends_on = date.fromisoformat(row["ends_on"])
        minutes = int(row["minutes"])
        if row["by_rate"] == 0:
            days = legacy_days(database, row["invoice_id"], row["client_id"], first, row["billed"])
            if days is not None:
                minutes = sum(m for day, m in days.items() if starts_on <= day <= ends_on)
        if minutes:
            rows.append(
                LineOverPause(
                    line_id=str(row["line_id"]),
                    number=str(row["number"]),
                    funder_reference=str(row["funder"]),
                    client_reference=str(row["client_reference"]),
                    minutes=minutes,
                    starts_on=starts_on,
                    ends_on=ends_on,
                    period_start=first,
                    period_end=date.fromisoformat(row["period_end"]),
                )
            )
    return LineOverPauseReport(rows=tuple(rows))
