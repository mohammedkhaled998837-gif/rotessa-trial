"""Which carer documents have run out, and for how long the carer has been without them.

The credential expiry report says when documents run out and the compliance pack shows what has
lapsed. Neither names the carer and the document: a carer whose right to work ran out last month is
a placement that has to stop, and a count of lapsed documents does not say who to stand down.

A document counts as lapsed when its expiry is on or before the day the report is run, read from
the latest record of that kind for the carer, so a renewal already in hand is not counted.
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


@dataclass(frozen=True, slots=True)
class LapsedDocument:
    """One carer and one document that has run out."""

    carer_reference: str
    kind: str
    expired_on: date
    lapsed_days: int


@dataclass(frozen=True, slots=True)
class CredentialLapsed:
    """Every lapsed document, the longest lapsed first."""

    as_of: date
    rows: tuple[LapsedDocument, ...]

    @property
    def documents(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def longest_days(self) -> int:
        return max((row.lapsed_days for row in self.rows), default=0)


def credential_lapsed(
    database: Database, *, as_of: date, lookback_days: int = 1825
) -> CredentialLapsed:
    """Which carer documents have run out as of a day."""
    records: Sequence[CarerCredential] = credential_store.expiring_between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    latest: dict[tuple[str, CredentialKind], CarerCredential] = {}
    for record in records:
        key = (record.carer_id, record.kind)
        held = latest.get(key)
        if held is None or record.issued_on > held.issued_on:
            latest[key] = record

    rows: list[LapsedDocument] = []
    for (carer_id, kind), record in latest.items():
        expired_on = record.expires_on
        if expired_on is None or expired_on > as_of:
            continue
        rows.append(
            LapsedDocument(
                carer_reference=_reference(database, carer_id),
                kind=str(kind),
                expired_on=expired_on,
                lapsed_days=(as_of - expired_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.lapsed_days, row.carer_reference, row.kind))
    return CredentialLapsed(as_of=as_of, rows=tuple(rows))


def _reference(database: Database, carer_id: str) -> str:
    """The carer's reference, as the rest of the desk reads them."""
    return carer_store.get(database, carer_id).reference
