"""Which active carers had no visit at all in the window.

The carer hours report says how much each carer delivered and the unassigned hours report says what
nobody was booked for. Neither names the carer who was available and had nothing: a carer with no
visits for a month is someone the agency keeps on the books and does not use, or one about to leave.

A carer is idle when they are active on the books and no visit in the window names them, whatever
became of the visit, so a carer whose only work was cancelled still counts as idle.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class IdleCarer:
    """One active carer with nothing in the window."""

    carer_reference: str
    contracted_minutes_per_week: int


@dataclass(frozen=True, slots=True)
class CarerIdle:
    """The active carers with no visit, and how many there are."""

    carers_on_books: int
    rows: tuple[IdleCarer, ...]

    @property
    def idle(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the active carers who had nothing."""
        if self.carers_on_books == 0:
            return None
        return self.idle / self.carers_on_books


def carer_idle(database: Database, *, start: date, end: date) -> CarerIdle:
    """Which active carers had no visit in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)
    worked = {visit.carer_id for visit in visits if visit.carer_id is not None}

    rows = [
        IdleCarer(
            carer_reference=carer.reference,
            contracted_minutes_per_week=carer.contracted_minutes_per_week,
        )
        for carer in active
        if carer.id not in worked
    ]
    rows.sort(key=lambda row: row.carer_reference)
    return CarerIdle(carers_on_books=len(active), rows=tuple(rows))
