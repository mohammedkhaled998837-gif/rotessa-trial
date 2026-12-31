"""How often each carer's visits happen, and what the ones that did not cost.

The absence report says who was away and the missed-visit report says which visits were not done.
Neither says who the misses belong to: a carer who misses one visit a month for a year is a
conversation, and a rota where the misses are spread evenly is a rota with a different problem.

A visit is counted against the carer it was given to, and only in the states where somebody was
expected: a planned visit nobody is on is a gap in the rota rather than a carer's miss. The value
of a miss is the care the client did not get, priced at what their contract pays for it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit

#: The states in which the visit was somebody's to work, so a miss is theirs to answer for.
EXPECTED_STATES = (
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


@dataclass(frozen=True, slots=True)
class CarerReliability:
    """One carer's visits in the window, and the ones that did not happen."""

    carer_reference: str
    carer_name: str
    rostered: int
    completed: int
    missed: int
    missed_minutes: int
    missed_value_cents: int

    @property
    def missed_bp(self) -> int:
        """The share of the carer's visits that were missed, in basis points."""
        if self.rostered <= 0:
            return 0
        return round(self.missed * 10_000 / self.rostered)


@dataclass(frozen=True, slots=True)
class CarerReliabilityReport:
    """Every carer who was rostered in the window, the worst miss rate first."""

    rows: tuple[CarerReliability, ...]

    @property
    def rostered(self) -> int:
        return sum(row.rostered for row in self.rows)

    @property
    def missed(self) -> int:
        return sum(row.missed for row in self.rows)

    @property
    def missed_value_cents(self) -> int:
        return sum(row.missed_value_cents for row in self.rows)


def carer_reliability(database: Database, *, start: date, end: date) -> CarerReliabilityReport:
    """Each carer's visits and misses in the window, priced at what the care was worth."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[Visit]] = {}
    for visit in visit_store.between(database, start=start, end=end, states=EXPECTED_STATES):
        if visit.carer_id is None:
            continue
        counted.setdefault(visit.carer_id, []).append(visit)
    names: dict[str, tuple[str, str]] = {}
    rates: dict[tuple[str, date], int] = {}
    rows: list[CarerReliability] = []
    for carer_id, visits in counted.items():
        missed = [visit for visit in visits if visit.state is VisitState.MISSED]
        if carer_id not in names:
            carer = carer_store.get(database, carer_id)
            names[carer_id] = (carer.reference, carer.name)
        missed_minutes = sum(visit.duration_minutes for visit in missed)
        rows.append(
            CarerReliability(
                carer_reference=names[carer_id][0],
                carer_name=names[carer_id][1],
                rostered=len(visits),
                completed=sum(1 for visit in visits if visit.state is VisitState.COMPLETED),
                missed=len(missed),
                missed_minutes=missed_minutes,
                missed_value_cents=sum(_value_of(database, rates, visit) for visit in missed),
            )
        )
    return CarerReliabilityReport(
        rows=tuple(sorted(rows, key=lambda row: (-row.missed_bp, -row.missed, row.carer_reference)))
    )


def _value_of(database: Database, rates: dict[tuple[str, date], int], visit: Visit) -> int:
    """What one missed visit was worth, at the rate its client's contract pays that day."""
    client = party_store.get_client(database, visit.client_id)
    key = (client.funder_id, visit.visit_date)
    rate = rates.get(key)
    if rate is None:
        funder = party_store.get_funder(database, client.funder_id)
        rate = rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            funder.id,
            visit.visit_date,
            fallback_cents=funder.hourly_rate_cents,
        )
        rates[key] = rate
    return round_half_away(visit.duration_minutes * rate, 60)
