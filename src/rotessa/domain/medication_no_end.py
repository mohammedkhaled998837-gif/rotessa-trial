"""The medicines running with no end date on the prescription.

A medicine is recorded with the day it starts and, when the surgery says so, the day it stops. One
with no end date stays in force for ever: it keeps appearing in every round, the carer keeps being
asked for a dose nobody has reviewed, and the medication reports count it as live care.

A medicine counts when it is active and carries no end date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import MedStatus
from rotessa.store import medication as med_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MedicineWithoutEnd:
    """One active medicine that never runs out."""

    client_reference: str
    client_name: str
    name: str
    dose: str
    starts_on: date


@dataclass(frozen=True, slots=True)
class MedicationNoEnd:
    """Every active medicine with no end date, by client."""

    rows: tuple[MedicineWithoutEnd, ...]

    @property
    def medicines(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_no_end(database: Database) -> MedicationNoEnd:
    """Which active medicines carry no end date."""
    rows: list[MedicineWithoutEnd] = []
    for client in client_store.list_clients(database):
        for medicine in med_store.for_client(database, client.id):
            if medicine.status is not MedStatus.ACTIVE or medicine.ends_on is not None:
                continue
            rows.append(
                MedicineWithoutEnd(
                    client_reference=client.reference,
                    client_name=client.name,
                    name=medicine.name,
                    dose=medicine.dose,
                    starts_on=medicine.starts_on,
                )
            )
    rows.sort(key=lambda row: (row.client_reference, row.name))
    return MedicationNoEnd(rows=tuple(rows))
