"""Every contract's week measured against the floor it agreed to pay for.

A funder agrees a floor on the minutes it will pay for in a week, and the agency books care
against it. Nothing in the desk compares the two: a week can come in under the floor for months
and the only trace is the money that never arrived.

The report reads the terms in force at the start of the week, not the terms as they stand now,
so a renegotiated contract is judged against what it owed at the time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.store import parties as party_store
from rotessa.store import terms as term_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ContractWeek:
    """One funder's week, its floor, and what was delivered against it."""

    funder_reference: str
    funder_name: str
    minimum_minutes: int
    delivered_minutes: int

    @property
    def shortfall_minutes(self) -> int:
        return max(0, self.minimum_minutes - self.delivered_minutes)

    @property
    def met(self) -> bool:
        return self.delivered_minutes >= self.minimum_minutes


@dataclass(frozen=True, slots=True)
class ContractWeekReport:
    """Every contract with terms in force, worst shortfall first."""

    week_start: date
    rows: tuple[ContractWeek, ...]

    @property
    def short(self) -> tuple[ContractWeek, ...]:
        return tuple(row for row in self.rows if not row.met)

    @property
    def shortfall_minutes(self) -> int:
        return sum(row.shortfall_minutes for row in self.rows)


def contract_week(database: Database, *, week_start: date) -> ContractWeekReport:
    """Which contracts fell short of the floor their terms set."""
    week_end = week_start + timedelta(days=6)
    delivered = term_store.delivered_minutes_by_funder(database, start=week_start, end=week_end)
    rows = []
    for funder_id, terms in term_store.terms_in_force(database, on=week_start).items():
        funder = party_store.get_funder(database, funder_id)
        rows.append(
            ContractWeek(
                funder_reference=funder.reference,
                funder_name=funder.name,
                minimum_minutes=terms.minimum_weekly_minutes,
                delivered_minutes=delivered.get(funder_id, 0),
            )
        )
    rows.sort(key=lambda row: (-row.shortfall_minutes, row.funder_reference))
    return ContractWeekReport(week_start=week_start, rows=tuple(rows))
