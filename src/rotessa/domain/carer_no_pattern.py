"""The carers who have recorded no day they cannot work.

A carer's pattern is the days they are never available: a school run, a second job, a day they keep
for their own family. The rota reads it before it offers a visit, so a carer with no pattern on file
can be put on any day of the week, and the first time anybody finds out about the school run is the
morning the visit is missed.

A carer counts when they are active and no pattern day is recorded.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerWithoutPattern:
    """One active carer the rota can put on any day."""

    carer_reference: str
    carer_name: str
    contracted_minutes_per_week: int
    skills: int


@dataclass(frozen=True, slots=True)
class CarerNoPattern:
    """Every such carer, by reference."""

    rows: tuple[CarerWithoutPattern, ...]
    active_carers: int

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def contracted_minutes(self) -> int:
        return sum(row.contracted_minutes_per_week for row in self.rows)


def carer_no_pattern(database: Database) -> CarerNoPattern:
    """Which active carers have no day recorded that they cannot work."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    rows = [
        CarerWithoutPattern(
            carer_reference=carer.reference,
            carer_name=carer.name,
            contracted_minutes_per_week=carer.contracted_minutes_per_week,
            skills=len(carer_store.skills_for(database, carer.id)),
        )
        for carer in active
        if not carer_store.patterns_for(database, carer.id)
    ]
    rows.sort(key=lambda row: row.carer_reference)
    return CarerNoPattern(rows=tuple(rows), active_carers=len(active))
