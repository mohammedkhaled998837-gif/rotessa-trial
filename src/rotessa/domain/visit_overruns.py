"""The visits that ran longer than they were booked for, and the care nobody billed.

The short visit report is the client's side of a visit that did not last as long as the
plan said. This is the other side: the carer who stayed, because the client needed it or
because the handover ran on, delivering care the funder was never asked to pay for. It is
real work and real pay, and no report counts it.

The line between rounding and an overrun is the completion rule's own line, read the other
way round, so a visit that overran by more than it would have been allowed to fall short
is the visit this report lists. The value is what those minutes would have billed at the
client's funder rate, which is the money the agency chose not to ask for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.visits import SHORTFALL_GRACE_MINUTES
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


def overrun_is_material(booked_minutes: int, delivered: int) -> bool:
    """Whether delivering this much more than the booking is more than rounding."""
    extra = delivered - booked_minutes
    return extra > max(SHORTFALL_GRACE_MINUTES, booked_minutes // 10)


@dataclass(frozen=True, slots=True)
class ClientOverruns:
    """One client's overrunning visits, the extra minutes and what they would have billed."""

    client_reference: str
    client_name: str
    rate_cents: int
    visits: int
    extra_minutes: int

    @property
    def value_cents(self) -> int:
        """What the extra minutes would have billed at the funder's hourly rate."""
        return round(self.extra_minutes * self.rate_cents / 60)


@dataclass(frozen=True, slots=True)
class OverrunReport:
    """A window's unbilled care, the client it cost the most for first."""

    clients: tuple[ClientOverruns, ...]

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.clients)

    @property
    def extra_minutes(self) -> int:
        return sum(row.extra_minutes for row in self.clients)

    @property
    def value_cents(self) -> int:
        return sum(row.value_cents for row in self.clients)


def visit_overruns(database: Database, *, start: date, end: date) -> OverrunReport:
    """The completed visits that overran materially, one client at a time."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered
        if delivered is None or not overrun_is_material(visit.duration_minutes, delivered):
            continue
        entry = counted.setdefault(visit.client_id, [0, 0])
        entry[0] += 1
        entry[1] += delivered - visit.duration_minutes
    rows: list[ClientOverruns] = []
    for client_id, (visits, extra) in counted.items():
        client = party_store.get_client(database, client_id)
        funder = party_store.get_funder(database, client.funder_id)
        rows.append(
            ClientOverruns(
                client_reference=client.reference,
                client_name=client.name,
                rate_cents=funder.hourly_rate_cents,
                visits=visits,
                extra_minutes=extra,
            )
        )
    return OverrunReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.value_cents, row.client_reference)))
    )
