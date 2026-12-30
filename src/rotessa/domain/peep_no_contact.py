"""The refuge plans with nobody to ring.

A personal emergency evacuation plan is written for the night something goes wrong: where the exits
are, how to get out, and who to ring. The contact is the part a carer reaches for at three in the
morning, and it is optional on the record, so a plan can be signed off, reviewed and filed with an
empty name and an empty number.

A plan counts when it names no contact, no number, or neither.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import parties as client_store
from rotessa.store import peeps as peep_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class PeepWithoutContact:
    """One refuge plan with nobody to ring."""

    client_reference: str
    client_name: str
    reviewed_on: date
    has_name: bool
    has_phone: bool


@dataclass(frozen=True, slots=True)
class PeepNoContact:
    """Every such plan, by client reference."""

    rows: tuple[PeepWithoutContact, ...]
    plans: int

    @property
    def without_contact(self) -> int:
        return len(self.rows)

    @property
    def no_number(self) -> int:
        return sum(1 for row in self.rows if not row.has_phone)


def peep_no_contact(database: Database) -> PeepNoContact:
    """Which refuge plans carry no contact name or no contact number."""
    plans = peep_store.all_plans(database)
    rows: list[PeepWithoutContact] = []
    for plan in plans:
        has_name = bool((plan.contact_name or "").strip())
        has_phone = bool((plan.contact_phone or "").strip())
        if has_name and has_phone:
            continue
        client = client_store.get_client(database, plan.client_id)
        rows.append(
            PeepWithoutContact(
                client_reference=client.reference,
                client_name=client.name,
                reviewed_on=plan.reviewed_on,
                has_name=has_name,
                has_phone=has_phone,
            )
        )
    rows.sort(key=lambda row: row.client_reference)
    return PeepNoContact(rows=tuple(rows), plans=len(plans))
