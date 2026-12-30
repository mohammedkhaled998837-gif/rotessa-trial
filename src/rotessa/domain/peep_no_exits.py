"""The refuge plans that do not say how to get out.

A personal emergency evacuation plan exists for one reason: to tell a carer how to get a person
out of the building when they cannot use the stairs or cannot be woken. The exits field is that
answer. The record can be written, reviewed and filed with it empty, and the plan then says who to
ring about an evacuation nobody has described.

A plan counts when its exits are blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import parties as client_store
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PeepWithoutExits:
    """One refuge plan with no way out written on it."""

    client_reference: str
    client_name: str
    reviewed_on: date
    lives_alone: bool
    has_key_access: bool


@dataclass(frozen=True, slots=True)
class PeepNoExits:
    """Every such plan, by client reference."""

    rows: tuple[PeepWithoutExits, ...]
    plans: int

    @property
    def without_exits(self) -> int:
        return len(self.rows)


def peep_no_exits(database: Database) -> PeepNoExits:
    """Which refuge plans say nothing about how to get out."""
    plans = peep_store.all_plans(database)
    rows: list[PeepWithoutExits] = []
    for plan in plans:
        if (plan.exits or "").strip():
            continue
        client = client_store.get_client(database, plan.client_id)
        rows.append(
            PeepWithoutExits(
                client_reference=client.reference,
                client_name=client.name,
                reviewed_on=plan.reviewed_on,
                lives_alone=plan.lives_alone,
                has_key_access=bool((plan.key_access or "").strip()),
            )
        )
    rows.sort(key=lambda row: row.client_reference)
    return PeepNoExits(rows=tuple(rows), plans=len(plans))
