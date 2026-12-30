"""How far apart a carer's supervision conversations actually fall.

The supervision report says who is missing one and when the next is due, which is the diary
question. The interval is the practice question: a carer seen every six weeks is being
supervised, and a carer seen twice in one month and then not for a quarter is being seen
when somebody remembers.

The interval is the average of the gaps between one conversation and the next inside the
window, so a carer with one conversation has no interval to give and is shown with a dash
rather than with a perfect one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerInterval:
    """One carer's conversations in the window and the gap between them."""

    carer_reference: str
    carer_name: str
    conversations: int
    gap_days: int
    last_held_on: date | None

    @property
    def average_gap_days(self) -> int | None:
        """The days between one conversation and the next, or none if there is one only."""
        if self.conversations < 2:
            return None
        return self.gap_days // (self.conversations - 1)


@dataclass(frozen=True, slots=True)
class IntervalReport:
    """A window's supervision intervals, the longest first."""

    carers: tuple[CarerInterval, ...]

    @property
    def conversations(self) -> int:
        return sum(row.conversations for row in self.carers)


def supervision_interval(database: Database, *, start: date, end: date) -> IntervalReport:
    """Every active carer's supervision interval in the window, longest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    held: dict[str, list[date]] = {}
    for supervision in supervision_store.between(database, start=start, end=end):
        held.setdefault(supervision.carer_id, []).append(supervision.held_on)
    rows: list[CarerInterval] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE, limit=None):
        days = sorted(held.get(carer.id, []))
        gap = sum((later - earlier).days for earlier, later in pairwise(days))
        rows.append(
            CarerInterval(
                carer_reference=carer.reference,
                carer_name=carer.name,
                conversations=len(days),
                gap_days=gap,
                last_held_on=days[-1] if days else None,
            )
        )
    return IntervalReport(
        carers=tuple(
            sorted(
                rows,
                key=lambda row: (
                    -100_000 if row.average_gap_days is None else -row.average_gap_days,
                    row.carer_reference,
                ),
            )
        )
    )
