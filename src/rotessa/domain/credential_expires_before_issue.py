"""The carer documents that ran out before the day they were issued.

A document is issued on one day and runs out on a later one. A record whose expiry is before its
issue date is a date keyed in the wrong box: the clearance reads as current while it has in fact
already lapsed, and the carer keeps working on it.

A document counts when it was issued in the window, it has an expiry day, and that day is before the
issue day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import credentials as credential_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CredentialExpiresBeforeIssue:
    """One document that lapsed before it was issued."""

    credential_id: str
    carer_reference: str
    kind: str
    issued_on: date
    expires_on: date

    @property
    def days_short(self) -> int:
        return (self.issued_on - self.expires_on).days


@dataclass(frozen=True, slots=True)
class CredentialExpiresBeforeIssueReport:
    """Every such document."""

    rows: tuple[CredentialExpiresBeforeIssue, ...]

    @property
    def documents(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def credential_expires_before_issue(
    database: Database, *, start: date, end: date
) -> CredentialExpiresBeforeIssueReport:
    """Which documents lapsed before they were issued."""
    rows = [
        CredentialExpiresBeforeIssue(
            credential_id=str(row["credential_id"]),
            carer_reference=str(row["carer_reference"]),
            kind=str(row["kind"]),
            issued_on=date.fromisoformat(str(row["issued_on"])),
            expires_on=date.fromisoformat(str(row["expires_on"])),
        )
        for row in credential_store.expiring_before_issue(database, start=start, end=end)
    ]
    return CredentialExpiresBeforeIssueReport(rows=tuple(rows))
