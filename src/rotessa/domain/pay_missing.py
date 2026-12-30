"""The carers who delivered care nobody ran a pay line for.

The unpaid pay report counts the periods nobody has paid, and what each carer is owed counts the
money waiting in lines that exist. Neither can see the carer with no line at all: their visits are
in the diary, the hours were delivered and billed to the funder, and the pay run never picked them
up, so there is no unpaid line to count and no amount to chase.

A carer counts when they have completed visits in the window and no live pay line whose period
overlaps it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnpaidCarer:
    """One carer whose delivered hours never reached a pay run."""

    carer_reference: str
    carer_name: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class PayMissing:
    """Every carer left off a pay run in the window, the most hours first."""

    rows: tuple[UnpaidCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)


def pay_missing(database: Database, *, start: date, end: date) -> PayMissing:
    """Which carers delivered care in the window with no pay line covering it."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    delivered: dict[str, list[int]] = {}
    for visit in visit_store.completed_between(database, start=start, end=end):
        if visit.carer_id is None:
            continue
        entry = delivered.setdefault(visit.carer_id, [0, 0])
        entry[0] += 1
        entry[1] += visit.minutes_delivered or 0
    covered = {line.carer_id for line in pay_store.covering_between(database, start=start, end=end)}

    rows: list[UnpaidCarer] = []
    for carer_id, (visits, minutes) in delivered.items():
        if carer_id in covered:
            continue
        carer = carer_store.get(database, carer_id)
        rows.append(
            UnpaidCarer(
                carer_reference=carer.reference,
                carer_name=carer.name,
                visits=visits,
                minutes=minutes,
            )
        )
    rows.sort(key=lambda row: (-row.minutes, row.carer_reference))
    return PayMissing(rows=tuple(rows))
