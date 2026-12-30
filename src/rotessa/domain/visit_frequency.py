"""Whether each client is getting the visits their plan asks for, not just the minutes.

A minutes report can be satisfied by the wrong rota: three long visits instead of five short
ones add up to the same care on paper and are a different service to live through. The
frequency is the number of visits the plan asks for each week against the number the rota
delivered, and it is the count a family notices first.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.timeframe import week_bounds
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which a visit was delivered or is still expected to be.
EXPECTED_STATES = ("assigned", "in_progress", "completed")


@dataclass(frozen=True, slots=True)
class ClientFrequency:
    """One client's promised visits a week against the ones the rota delivered."""

    client_reference: str
    planned_visits: int
    delivered_visits: int

    @property
    def delivered_bp(self) -> int:
        """The visits delivered as a share of the visits promised, in basis points."""
        if self.planned_visits <= 0:
            return 0
        return (self.delivered_visits * 10_000) // self.planned_visits


def _weeks_in(start: date, end: date) -> int:
    first = week_bounds(start)[0]
    last = week_bounds(end)[0]
    return ((last - first).days // 7) + 1


def visit_frequency(database: Database, *, start: date, end: date) -> list[ClientFrequency]:
    """Every active client with a plan, the one served least often first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    weeks = _weeks_in(start, end)
    delivered: dict[str, int] = {}
    for visit in visit_store.between(database, start=start, end=end):
        if visit.state.value not in EXPECTED_STATES:
            continue
        delivered[visit.client_id] = delivered.get(visit.client_id, 0) + 1
    rows: list[ClientFrequency] = []
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None:
            continue
        planned = len(plan_store.plan_visits_for(database, plan.id)) * weeks
        if planned <= 0:
            continue
        rows.append(
            ClientFrequency(
                client_reference=client.reference,
                planned_visits=planned,
                delivered_visits=delivered.get(client.id, 0),
            )
        )
    return sorted(rows, key=lambda row: (row.delivered_bp, row.client_reference))
