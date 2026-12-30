"""The visits that were called off, and what calling them off cost.

A missed-visit report says the care did not happen and why nobody was there; a
cancellation is the other thing entirely: somebody decided in advance that the visit
would not be delivered, and the reason they gave is recorded against it. The minutes
are the money the agency did not earn and the care the client did not get, so a
cancellation is read twice - as revenue at risk and as a sign about the plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CancelledVisit:
    """One visit that was called off, with the reason somebody wrote down."""

    client_reference: str
    visit_date: date
    minutes: int
    reason: str


@dataclass(frozen=True, slots=True)
class CancellationReason:
    """One reason the visits were called off, and what it came to."""

    reason: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class ClientCancellations:
    """One client's cancelled visits, and the minutes the agency did not earn."""

    client_reference: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class CancellationSummary:
    """A window's cancellations: how many, how much care, and the reasons given."""

    visits: int
    minutes: int
    reasons: tuple[CancellationReason, ...]

    @property
    def average_minutes(self) -> int:
        """How long a cancelled visit was, on average, in whole minutes."""
        if self.visits == 0:
            return 0
        return self.minutes // self.visits


def cancellations(database: Database, *, start: date, end: date) -> list[CancelledVisit]:
    """Every visit cancelled in the window, by the day it was meant to happen."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[CancelledVisit] = []
    for visit in visit_store.cancelled_between(database, start=start, end=end):
        client = party_store.get_client(database, visit.client_id)
        rows.append(
            CancelledVisit(
                client_reference=client.reference,
                visit_date=visit.visit_date,
                minutes=visit.duration_minutes,
                reason=visit.outcome_note or "no reason recorded",
            )
        )
    return rows


def summarise(rows: list[CancelledVisit]) -> CancellationSummary:
    """The window's cancellations added up, with the reasons biggest first."""
    totals: dict[str, list[int]] = {}
    for row in rows:
        entry = totals.setdefault(row.reason, [0, 0])
        entry[0] += 1
        entry[1] += row.minutes
    reasons = tuple(
        CancellationReason(reason=reason, visits=counts[0], minutes=counts[1])
        for reason, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    )
    return CancellationSummary(
        visits=len(rows),
        minutes=sum(row.minutes for row in rows),
        reasons=reasons,
    )


def by_client(rows: list[CancelledVisit]) -> list[ClientCancellations]:
    """The same cancellations split by client, the most minutes lost first.

    A client who calls visits off every week is a conversation about the plan; the
    total says how much care was lost, and this says where to have it.
    """
    totals: dict[str, list[int]] = {}
    for row in rows:
        entry = totals.setdefault(row.client_reference, [0, 0])
        entry[0] += 1
        entry[1] += row.minutes
    return [
        ClientCancellations(client_reference=reference, visits=counts[0], minutes=counts[1])
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]
