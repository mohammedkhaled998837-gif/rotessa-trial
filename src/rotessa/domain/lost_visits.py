"""The care that did not happen, and what it was worth.

Every delivery report measures what arrived. The visits that were missed and the visits
that were cancelled are counted elsewhere, but never priced, so the office can see that
fourteen visits were missed without seeing that they were two days of care a funder would
have paid for. This report prices them: the minutes nobody delivered, at the rate the
client's funder pays for an hour.

The two kinds are kept apart because they are not the same money. A missed visit is care
that was owed and did not happen, and it is the one a funder can decline to pay for or ask
about. A cancelled visit was called off, usually in advance and often not billable at all,
so it is counted and left out of the value rather than added to it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LostVisit:
    """One client's missed and cancelled care in the window, and what the missed part was worth."""

    client_reference: str
    client_name: str
    value_cents: int
    missed_visits: int
    missed_minutes: int
    cancelled_visits: int
    cancelled_minutes: int


@dataclass(frozen=True, slots=True)
class LostVisitReport:
    """A window's lost care, the client who lost the most value first."""

    clients: tuple[LostVisit, ...]

    @property
    def missed_minutes(self) -> int:
        return sum(row.missed_minutes for row in self.clients)

    @property
    def cancelled_minutes(self) -> int:
        return sum(row.cancelled_minutes for row in self.clients)

    @property
    def value_cents(self) -> int:
        return sum(row.value_cents for row in self.clients)


def lost_visits(database: Database, *, start: date, end: date) -> LostVisitReport:
    """The missed and cancelled visits in the window, one client at a time."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates = DayRates(database)
    counted: dict[str, dict[str, int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.MISSED, VisitState.CANCELLED)
    ):
        entry = counted.setdefault(
            visit.client_id,
            {
                "missed_visits": 0,
                "missed_minutes": 0,
                "cancelled_visits": 0,
                "cancelled_minutes": 0,
                "worth": 0,
            },
        )
        if visit.state is VisitState.MISSED:
            entry["missed_visits"] += 1
            entry["missed_minutes"] += visit.duration_minutes
            entry["worth"] += visit.duration_minutes * rates.contract(
                visit.client_id, visit.visit_date
            )
        else:
            entry["cancelled_visits"] += 1
            entry["cancelled_minutes"] += visit.duration_minutes
    rows: list[LostVisit] = []
    for client_id, entry in counted.items():
        client = party_store.get_client(database, client_id)
        rows.append(
            LostVisit(
                client_reference=client.reference,
                client_name=client.name,
                value_cents=round_half_away(entry["worth"], 60),
                missed_visits=entry["missed_visits"],
                missed_minutes=entry["missed_minutes"],
                cancelled_visits=entry["cancelled_visits"],
                cancelled_minutes=entry["cancelled_minutes"],
            )
        )
    return LostVisitReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.value_cents, row.client_reference)))
    )
