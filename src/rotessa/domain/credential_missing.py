"""Which active carers have no document of a given kind on record at all.

The credential expiry report says when documents run out and the lapsed report names the ones
already past. Neither finds the carer who never had one: a carer with no right to work on record is
not expired, because nothing was ever recorded, and the reports read as a clean file.

A carer counts when they are active on the books and hold no document of the kind asked for.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import CarerStatus, CredentialKind
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class MissingCarer:
    """One active carer with no document of the kind asked for."""

    carer_reference: str


@dataclass(frozen=True, slots=True)
class CredentialMissing:
    """The active carers missing the document, and how many are on the books."""

    kind: str
    carers_on_books: int
    rows: tuple[MissingCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float | None:
        """The share of the active carers with nothing on record."""
        if self.carers_on_books == 0:
            return None
        return self.carers / self.carers_on_books


def credential_missing(database: Database, *, kind: CredentialKind) -> CredentialMissing:
    """Which active carers have no document of one kind."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)

    rows: list[MissingCarer] = []
    for carer in active:
        held = credential_store.for_carer(database, carer.id)
        if any(document.kind is kind for document in held):
            continue
        rows.append(MissingCarer(carer_reference=carer.reference))
    rows.sort(key=lambda row: row.carer_reference)
    return CredentialMissing(kind=str(kind), carers_on_books=len(active), rows=tuple(rows))
