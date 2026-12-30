"""How much of the rota each contract carried, month by month.

The funder hours share gives a contract's share of one window. A share of one window says nothing
about a contract that is growing into the agency or one that is quietly leaving it, and both are
visible only when the months are read apart.

The hours are the care delivered to each contract's clients in the month it was delivered, so a
month is the month the care happened rather than the month it was invoiced.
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
class FunderMonth:
    """One contract's delivered care in one month."""

    funder_reference: str
    month_start: date
    delivered_minutes: int


@dataclass(frozen=True, slots=True)
class FunderHoursTrend:
    """Every contract and month with care in it, a contract's months read together."""

    rows: tuple[FunderMonth, ...]

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def funders(self) -> int:
        return len({row.funder_reference for row in self.rows})


def funder_hours_trend(database: Database, *, start: date, end: date) -> FunderHoursTrend:
    """How much care each contract's clients had in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    funders: dict[str, str] = {}
    counted: dict[tuple[str, date], int] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        reference = funders.get(visit.client_id)
        if reference is None:
            client = party_store.get_client(database, visit.client_id)
            reference = party_store.get_funder(database, client.funder_id).reference
            funders[visit.client_id] = reference
        key = (reference, visit.visit_date.replace(day=1))
        counted[key] = counted.get(key, 0) + delivered
    rows = [
        FunderMonth(funder_reference=reference, month_start=month, delivered_minutes=minutes)
        for (reference, month), minutes in counted.items()
    ]
    return FunderHoursTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.funder_reference, row.month_start)))
    )
