"""The visits that began before their booked window opened.

The late start report is the visit that started after its window closed. This is the other
side: the carer who arrived early and started the clock before the agency had told the funder
the care would begin. The care happened, but the visit as recorded does not match the window
the funder agreed to pay for, and nothing lists it.

A visit counts when a start was recorded before the window opened and the visit was not missed
or cancelled, because those are already in the missed report.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, tzinfo

from rotessa.clock import UTC
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit

LEFT_OUT = (VisitState.MISSED, VisitState.CANCELLED)


@dataclass(frozen=True, slots=True)
class EarlyStart:
    """One visit that began before its window opened."""

    visit_id: str
    client_reference: str
    carer_reference: str
    visit_date: date
    window: str
    started_at_minute: int
    early_minutes: int


def early_starts(
    database: Database, *, start: date, end: date, zone: tzinfo = UTC
) -> list[EarlyStart]:
    """The visits in the window that began before their booked window opened."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits = visit_store.between(database, start=start, end=end)
    references: dict[str, str] = {}
    rows: list[EarlyStart] = []
    for visit in visits:
        if visit.started_at is None or visit.state in LEFT_OUT:
            continue
        local = visit.started_at.astimezone(zone)
        started_minute = local.hour * 60 + local.minute
        if started_minute >= visit.window_start_minute:
            continue
        rows.append(
            EarlyStart(
                visit_id=visit.id,
                client_reference=_reference(database, references, visit),
                carer_reference=_carer_reference(database, visit),
                visit_date=visit.visit_date,
                window=visit.window,
                started_at_minute=started_minute,
                early_minutes=visit.window_start_minute - started_minute,
            )
        )
    rows.sort(key=lambda row: (-row.early_minutes, row.visit_date, row.visit_id))
    return rows


def _reference(database: Database, cache: dict[str, str], visit: Visit) -> str:
    if visit.client_id not in cache:
        cache[visit.client_id] = party_store.get_client(database, visit.client_id).reference
    return cache[visit.client_id]


def _carer_reference(database: Database, visit: Visit) -> str:
    if visit.carer_id is None:
        return ""
    return carer_store.get(database, visit.carer_id).reference
