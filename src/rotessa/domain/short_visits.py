"""The visits that delivered materially less than they were booked for.

A missed visit is care that did not happen at all; a short visit is care that happened
and stopped early, which is the harder one to see. The completion rule already makes a
short visit explain itself, so the reason somebody wrote down is what this report reads:
the minutes the client did not get, and the sentence that says why.

The line between rounding and a gap is the completion rule's line rather than a second
one, so a visit that had to be explained is exactly a visit that appears here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.visits import delivered_minutes, is_short
from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ShortVisit:
    """One visit that stopped early, and the minutes the client did not get."""

    client_reference: str
    carer_reference: str
    visit_date: date
    booked_minutes: int
    delivered: int
    reason: str

    @property
    def shortfall(self) -> int:
        return self.booked_minutes - self.delivered


@dataclass(frozen=True, slots=True)
class CarerShortfall:
    """One carer's short visits, and the minutes they lost between them."""

    carer_reference: str
    visits: int
    shortfall_minutes: int


@dataclass(frozen=True, slots=True)
class ShortVisitSummary:
    """A window's short visits: how many, and how much care went missing."""

    visits: int
    shortfall_minutes: int
    booked_minutes: int

    @property
    def shortfall_bp(self) -> int:
        """The missing minutes as a share of the minutes that were booked."""
        if self.booked_minutes <= 0:
            return 0
        return (self.shortfall_minutes * 10_000) // self.booked_minutes


def short_visits(database: Database, *, start: date, end: date) -> list[ShortVisit]:
    """Every completed visit in the window that fell materially short, by the day it ran."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[ShortVisit] = []
    for visit in visit_store.completed_between(database, start=start, end=end):
        if not is_short(visit):
            continue
        client = party_store.get_client(database, visit.client_id)
        carer = carer_store.get(database, visit.carer_id) if visit.carer_id else None
        rows.append(
            ShortVisit(
                client_reference=client.reference,
                carer_reference=carer.reference if carer is not None else "unassigned",
                visit_date=visit.visit_date,
                booked_minutes=visit.duration_minutes,
                delivered=delivered_minutes(visit),
                reason=visit.outcome_note or "no reason recorded",
            )
        )
    return rows


def summarise(rows: list[ShortVisit]) -> ShortVisitSummary:
    """The window's short visits added up, with the share of the booking they lost."""
    return ShortVisitSummary(
        visits=len(rows),
        shortfall_minutes=sum(row.shortfall for row in rows),
        booked_minutes=sum(row.booked_minutes for row in rows),
    )


def by_carer(rows: list[ShortVisit]) -> list[CarerShortfall]:
    """The same visits per carer, the most minutes lost first.

    A carer who is short once has had a bad day; a carer at the top of this list every
    month is a supervision conversation, and the total says how much care it is.
    """
    totals: dict[str, list[int]] = {}
    for row in rows:
        entry = totals.setdefault(row.carer_reference, [0, 0])
        entry[0] += 1
        entry[1] += row.shortfall
    return [
        CarerShortfall(carer_reference=reference, visits=counts[0], shortfall_minutes=counts[1])
        for reference, counts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]
