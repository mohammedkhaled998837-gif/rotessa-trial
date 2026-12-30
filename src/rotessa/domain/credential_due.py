"""Which carer documents run out soon, named per carer and document.

The credential expiry report counts a month's renewals and the lapsed report names what has already
gone. The carer whose right to work ends in nine days sits between them: not lapsed, so the lapsed
report is silent, and a monthly count does not say who to chase.

A document is due when its expiry falls after the day the report is run and no later than the
horizon, read from the latest record of that kind for the carer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.specs.enums import CredentialKind
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential

#: The days ahead a document counts as due within.
DEFAULT_HORIZON_DAYS = 30


@dataclass(frozen=True, slots=True)
class DueDocument:
    """One carer and one document running out soon."""

    carer_reference: str
    kind: str
    expires_on: date
    days_left: int


@dataclass(frozen=True, slots=True)
class CredentialDue:
    """Every document due inside the horizon, the soonest first."""

    as_of: date
    horizon_days: int
    rows: tuple[DueDocument, ...]

    @property
    def documents(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def credential_due(
    database: Database,
    *,
    as_of: date,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
) -> CredentialDue:
    """Which carer documents run out inside the horizon."""
    horizon = as_of + timedelta(days=horizon_days)
    records: Sequence[CarerCredential] = credential_store.expiring_between(
        database, start=as_of, end=horizon
    )

    latest: dict[tuple[str, CredentialKind], CarerCredential] = {}
    for record in records:
        key = (record.carer_id, record.kind)
        held = latest.get(key)
        if held is None or record.issued_on > held.issued_on:
            latest[key] = record

    rows: list[DueDocument] = []
    for (carer_id, kind), record in latest.items():
        expires_on = record.expires_on
        if expires_on is None or expires_on <= as_of or expires_on > horizon:
            continue
        rows.append(
            DueDocument(
                carer_reference=carer_store.get(database, carer_id).reference,
                kind=str(kind),
                expires_on=expires_on,
                days_left=(expires_on - as_of).days,
            )
        )
    rows.sort(key=lambda row: (row.expires_on, row.carer_reference, row.kind))
    return CredentialDue(as_of=as_of, horizon_days=horizon_days, rows=tuple(rows))
