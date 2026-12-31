"""The carers on the rota with no clearance of any kind on record.

The expiring and lapsed reports both read the credentials that exist. A carer with no credential
row at all is invisible to them: nothing is expiring and nothing has lapsed, so the compliance
reports read clean while the carer has never had a background check or a right-to-work recorded.

A carer counts when their record is active and no credential of any kind is held.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerWithoutCredential:
    """One active carer with nothing on file."""

    carer_reference: str
    carer_name: str


@dataclass(frozen=True, slots=True)
class CredentialNone:
    """Every active carer holding no credential, and what share of the rota that is."""

    rows: tuple[CarerWithoutCredential, ...]
    active_carers: int

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of active carers with nothing on file."""
        if self.active_carers == 0:
            return 0.0
        return round(100 * self.carers / self.active_carers, 1)


def credential_none(database: Database) -> CredentialNone:
    """Which active carers hold no credential at all."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    rows = [
        CarerWithoutCredential(carer_reference=carer.reference, carer_name=carer.name)
        for carer in active
        if not credential_store.for_carer(database, carer.id)
    ]
    rows.sort(key=lambda row: row.carer_reference)
    return CredentialNone(rows=tuple(rows), active_carers=len(active))
