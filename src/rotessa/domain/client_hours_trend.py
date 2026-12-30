"""How much care each client had, month by month.

The client hours share gives a client's share of one window. A client whose hours are halving is
visible only when the months are read apart, and that is the client whose care plan is about to be
reviewed or whose package is about to move.

The hours are the care delivered in the month it was delivered, so a month is the month the care
happened rather than the month it was invoiced.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientMonthHours:
    """One client's delivered care in one month."""

    client_reference: str
    month_start: date
    delivered_minutes: int


@dataclass(frozen=True, slots=True)
class ClientHoursTrend:
    """Every client and month with care in it, a client's months read together."""

    rows: tuple[ClientMonthHours, ...]

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def client_hours_trend(database: Database, *, start: date, end: date) -> ClientHoursTrend:
    """How much care each client had in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    references: dict[str, str] = {}
    counted: dict[tuple[str, date], int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        reference = references.get(visit.client_id)
        if reference is None:
            reference = party_store.get_client(database, visit.client_id).reference
            references[visit.client_id] = reference
        key = (reference, visit.visit_date.replace(day=1))
        counted[key] = counted.get(key, 0) + delivered
    rows = [
        ClientMonthHours(client_reference=reference, month_start=month, delivered_minutes=minutes)
        for (reference, month), minutes in counted.items()
    ]
    return ClientHoursTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.client_reference, row.month_start)))
    )
