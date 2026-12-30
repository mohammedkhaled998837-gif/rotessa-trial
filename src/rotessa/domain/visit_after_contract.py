"""Visits still on the rota for a day the contract no longer covers.

Serving notice sets the day a contract ends. The rota is built from care plans, which know
nothing about contracts, so visits keep appearing for days nobody is paying for unless somebody
looks. This report is that look: every visit dated after its client's contract ended.

The visit is not necessarily wrong. A local authority sometimes covers a client directly after
the contract ends, and the visit is care that still has to happen. What the report separates is
care that is funded and care that is being delivered on hope.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import VisitState
from rotessa.store import visit_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class VisitAfterContract:
    """One visit dated after the contract that funds it ended."""

    visit_id: str
    client_reference: str
    funder_reference: str
    visit_date: date
    ends_on: date
    state: str
    minutes_delivered: int | None

    @property
    def days_after(self) -> int:
        return (self.visit_date - self.ends_on).days


@dataclass(frozen=True, slots=True)
class VisitAfterContractReport:
    """Every such visit in a window, latest first."""

    rows: tuple[VisitAfterContract, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})

    @property
    def delivered_minutes(self) -> int:
        return sum(row.minutes_delivered or 0 for row in self.rows)

    @property
    def undelivered(self) -> int:
        return sum(1 for row in self.rows if row.state != VisitState.COMPLETED.value)


def visits_after_contract(
    database: Database, *, start: date, end: date
) -> VisitAfterContractReport:
    """Which visits fall on days their client's contract no longer covers."""
    rows = [
        VisitAfterContract(
            visit_id=str(row["visit_id"]),
            client_reference=str(row["client_reference"]),
            funder_reference=str(row["funder"]),
            visit_date=date.fromisoformat(str(row["visit_date"])),
            ends_on=date.fromisoformat(str(row["ends_on"])),
            state=str(row["state"]),
            minutes_delivered=(
                None if row["minutes_delivered"] is None else int(row["minutes_delivered"])
            ),
        )
        for row in visit_reports.visits_after_contract_end(database, start=start, end=end)
    ]
    return VisitAfterContractReport(rows=tuple(rows))
