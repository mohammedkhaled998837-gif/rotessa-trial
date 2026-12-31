"""The clearances recorded with no expiry, so nothing ever comes up for renewal.

The expiring and lapsed reports both read an expiry date. A background check or a right-to-work
written down without one never appears in either: the clearance looks valid for ever, the
renewal diary stays empty, and the file cannot say when it runs out.

A credential counts when it was recorded with no expiry date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CredentialWithoutExpiry:
    """One clearance that can never come due."""

    carer_reference: str
    carer_name: str
    kind: str
    reference: str
    issued_on: date


@dataclass(frozen=True, slots=True)
class CredentialNoExpiry:
    """Every clearance with no expiry, by carer reference."""

    rows: tuple[CredentialWithoutExpiry, ...]

    @property
    def credentials(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def credential_no_expiry(database: Database) -> CredentialNoExpiry:
    """Which clearances carry no expiry date."""
    rows: list[CredentialWithoutExpiry] = []
    for carer in carer_store.list_carers(database):
        for held in credential_store.for_carer(database, carer.id):
            if held.expires_on is not None:
                continue
            rows.append(
                CredentialWithoutExpiry(
                    carer_reference=carer.reference,
                    carer_name=carer.name,
                    kind=str(held.kind),
                    reference=held.reference,
                    issued_on=held.issued_on,
                )
            )
    rows.sort(key=lambda row: (row.carer_reference, row.kind))
    return CredentialNoExpiry(rows=tuple(rows))
