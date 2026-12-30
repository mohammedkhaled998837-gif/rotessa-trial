"""The medicines the carer is sent to give with nothing written about how.

A medicine row carries the name, the dose, the route and the minute it is due. The instructions
are what the carer reads at the door: with food, crush it, leave it in the box, ring the surgery
if it is refused. A dose with no instructions is a task with no guidance, and the medication
reports count it as care that was covered.

A medicine counts when it is active and carries no instructions.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import MedStatus
from rotessa.store import medication as med_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MedicationWithoutInstructions:
    """One active medicine with nothing written beside it."""

    client_reference: str
    client_name: str
    name: str
    dose: str
    due_minute: int
    starts_on: date


@dataclass(frozen=True, slots=True)
class MedicationNoInstructions:
    """Every active medicine with no instructions, by client."""

    rows: tuple[MedicationWithoutInstructions, ...]

    @property
    def medicines(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_no_instructions(database: Database) -> MedicationNoInstructions:
    """Which active medicines carry no instructions for the carer."""
    rows: list[MedicationWithoutInstructions] = []
    for client in client_store.list_clients(database):
        for medicine in med_store.for_client(database, client.id):
            if medicine.status is not MedStatus.ACTIVE or medicine.instructions.strip():
                continue
            rows.append(
                MedicationWithoutInstructions(
                    client_reference=client.reference,
                    client_name=client.name,
                    name=medicine.name,
                    dose=medicine.dose,
                    due_minute=medicine.due_minute,
                    starts_on=medicine.starts_on,
                )
            )
    rows.sort(key=lambda row: (row.client_reference, row.due_minute))
    return MedicationNoInstructions(rows=tuple(rows))
