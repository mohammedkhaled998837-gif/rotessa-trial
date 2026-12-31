"""Which visits were booked to a carer whose document had run out that day.

The lapsed report says what has run out now and the rota is built a week at a time. Neither
joins the two: a visit given to a carer whose background check expired in March is care
delivered by someone who should not have been on the rota, and the file reads clean because
nobody looked on the day.

A visit counts when it is live in the window, a carer is booked on it, and a document of that
carer had expired on or before the visit's day and was the latest record of its kind.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential, Visit


@dataclass(frozen=True, slots=True)
class LapsedVisit:
    """One visit given to a carer whose document had run out."""

    visit_id: str
    carer_reference: str
    visit_date: date
    kind: str
    expired_on: date


@dataclass(frozen=True, slots=True)
class CredentialOnDuty:
    """Every visit on a lapsed document, the earliest first."""

    rows: tuple[LapsedVisit, ...]

    @property
    def visits(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def credential_on_duty(
    database: Database, *, start: date, end: date, lookback_days: int = 1825
) -> CredentialOnDuty:
    """Which visits were booked to a carer with a lapsed document on the day."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits: Sequence[Visit] = visit_store.between(database, start=start, end=end)
    documents: Sequence[CarerCredential] = credential_store.expiring_between(
        database, start=start - timedelta(days=lookback_days), end=end
    )

    latest: dict[tuple[str, CredentialKind], CarerCredential] = {}
    for document in documents:
        key = (document.carer_id, document.kind)
        held = latest.get(key)
        if held is None or document.issued_on > held.issued_on:
            latest[key] = document

    rows: list[LapsedVisit] = []
    for visit in visits:
        if visit.carer_id is None:
            continue
        for (carer_id, kind), document in latest.items():
            if carer_id != visit.carer_id:
                continue
            expired_on = document.expires_on
            if expired_on is None or expired_on > visit.visit_date:
                continue
            rows.append(
                LapsedVisit(
                    visit_id=visit.id,
                    carer_reference=carer_store.get(database, visit.carer_id).reference,
                    visit_date=visit.visit_date,
                    kind=str(kind),
                    expired_on=expired_on,
                )
            )
    rows.sort(key=lambda row: (row.visit_date, row.carer_reference, row.visit_id))
    return CredentialOnDuty(rows=tuple(rows))
