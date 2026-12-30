"""The carers on the rota holding no skill at all.

Every visit that needs a skill is matched against what the carer holds, and the cover run refuses a
carer who lacks one. A carer with no skill recorded is refused by every such visit and can only take
the ones that ask for nothing, which is a rota slot nobody noticed they were losing.

A carer counts when their record is active and they hold no skill.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerWithoutSkill:
    """One active carer with nothing on their skill list."""

    carer_reference: str
    carer_name: str


@dataclass(frozen=True, slots=True)
class CarerNoSkill:
    """Every active carer holding no skill, and the share of the rota that is."""

    rows: tuple[CarerWithoutSkill, ...]
    active_carers: int

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of active carers with nothing recorded."""
        if self.active_carers == 0:
            return 0.0
        return round(100 * self.carers / self.active_carers, 1)


def carer_no_skill(database: Database) -> CarerNoSkill:
    """Which active carers hold no skill."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    rows = [
        CarerWithoutSkill(carer_reference=carer.reference, carer_name=carer.name)
        for carer in active
        if not carer_store.skills_for(database, carer.id)
    ]
    rows.sort(key=lambda row: row.carer_reference)
    return CarerNoSkill(rows=tuple(rows), active_carers=len(active))
