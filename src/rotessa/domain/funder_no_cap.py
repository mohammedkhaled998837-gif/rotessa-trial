"""The funders with no weekly minutes agreed, so no cap can be enforced.

The cap headroom report measures each client's week against the funder's cap. A funder with no cap
set is not in it: there is no number to measure against, so nothing is over, and care can be booked
past what anybody agreed to pay for.

A funder counts when it is active and carries no funded minutes per week.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.clock import SystemClock
from rotessa.specs.enums import FunderStatus
from rotessa.store import parties as funder_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class FunderWithoutCap:
    """One funder with no weekly cap."""

    funder_reference: str
    funder_name: str
    clients: int


@dataclass(frozen=True, slots=True)
class FunderNoCap:
    """Every funder with no cap, the one with the most clients first."""

    rows: tuple[FunderWithoutCap, ...]

    @property
    def funders(self) -> int:
        return len(self.rows)


def funder_no_cap(database: Database, *, as_of: date | None = None) -> FunderNoCap:
    """Which active funders carry no funded minutes per week."""
    rows: list[FunderWithoutCap] = []
    for funder in funder_store.list_funders(database, as_of=as_of or SystemClock().today()):
        if funder.status is not FunderStatus.ACTIVE or funder.funded_minutes_per_week is not None:
            continue
        rows.append(
            FunderWithoutCap(
                funder_reference=funder.reference,
                funder_name=funder.name,
                clients=len(funder_store.list_clients(database, funder_id=funder.id)),
            )
        )
    rows.sort(key=lambda row: (-row.clients, row.funder_reference))
    return FunderNoCap(rows=tuple(rows))
