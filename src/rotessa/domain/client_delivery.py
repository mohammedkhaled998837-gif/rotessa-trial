"""What each client's plan asks for against what the rota delivered.

A utilisation report reads the same question per carer, which is the question a rota
coordinator asks. A client's family asks the other one: is my mother getting the care the
plan says she should. The plan's weekly minutes are what was promised, the completed
visits are what arrived, and the difference is the conversation.

The plan side is the active version's weekly minutes multiplied by the weeks the window
touches, so a window that starts mid-week counts that week once rather than by days.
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


@dataclass(frozen=True, slots=True)
class ClientDelivery:
    """One client's planned minutes, the care delivered, and the share that arrived."""

    client_reference: str
    planned_minutes: int
    delivered_minutes: int

    @property
    def delivery_bp(self) -> int:
        """The care delivered as a share of the care planned, in basis points."""
        if self.planned_minutes <= 0:
            return 0
        return (self.delivered_minutes * 10_000) // self.planned_minutes

    @property
    def missing_minutes(self) -> int:
        """The care the plan promised and the rota did not deliver."""
        return max(self.planned_minutes - self.delivered_minutes, 0)


def _weeks_in(start: date, end: date) -> int:
    """Whole or partial weeks the window touches, counted as distinct weeks."""
    first = week_bounds(start)[0]
    last = week_bounds(end)[0]
    return ((last - first).days // 7) + 1


def client_delivery(database: Database, *, start: date, end: date) -> list[ClientDelivery]:
    """Every active client with a plan, the worst served first.

    A client whose plan asks for nothing is left out: there is no promise to measure, and
    a share of zero would read as a failure rather than as an empty plan.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    weeks = _weeks_in(start, end)
    delivered: dict[str, int] = {}
    for visit in visit_store.completed_between(database, start=start, end=end):
        minutes = (
            visit.minutes_delivered
            if visit.minutes_delivered is not None
            else visit.duration_minutes
        )
        delivered[visit.client_id] = delivered.get(visit.client_id, 0) + minutes
    rows: list[ClientDelivery] = []
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None:
            continue
        planned = plan_store.planned_minutes_per_week(database, plan.id) * weeks
        if planned <= 0:
            continue
        rows.append(
            ClientDelivery(
                client_reference=client.reference,
                planned_minutes=planned,
                delivered_minutes=delivered.get(client.id, 0),
            )
        )
    return sorted(rows, key=lambda row: (row.delivery_bp, row.client_reference))


def totals(rows: list[ClientDelivery]) -> tuple[int, int]:
    """The window's planned and delivered minutes across every client."""
    return (
        sum(row.planned_minutes for row in rows),
        sum(row.delivered_minutes for row in rows),
    )
