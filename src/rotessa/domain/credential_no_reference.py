"""The clearances with no certificate number.

A background check or a right-to-work has a number on it, and the number is what an inspector
asks for when the certificate itself is in a folder somewhere. A clearance recorded without one
cannot be checked against the issuing body, so the file says the carer is cleared and nothing
can prove it.

A credential counts when it carries no reference number.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CredentialWithoutReference:
    """One clearance with nothing to check it against."""

    carer_reference: str
    carer_name: str
    kind: str
    issued_on: date


@dataclass(frozen=True, slots=True)
class CredentialNoReference:
    """Every clearance with no number, by carer."""

    rows: tuple[CredentialWithoutReference, ...]

    @property
    def credentials(self) -> int:
        return len(self.rows)


def credential_no_reference(database: Database) -> CredentialNoReference:
    """Which clearances carry no reference number."""
    rows: list[CredentialWithoutReference] = []
    for carer in carer_store.list_carers(database):
        for held in credential_store.for_carer(database, carer.id):
            if held.reference.strip():
                continue
            rows.append(
                CredentialWithoutReference(
                    carer_reference=carer.reference,
                    carer_name=carer.name,
                    kind=str(held.kind),
                    issued_on=held.issued_on,
                )
            )
    rows.sort(key=lambda row: (row.carer_reference, row.kind))
    return CredentialNoReference(rows=tuple(rows))
