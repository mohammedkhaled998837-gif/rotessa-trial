"""Which carer documents run out in each month, and how many carers that leaves short.

The credential list shows what each carer holds and the compliance pack shows what has already
lapsed. Neither shows the month a batch of documents runs out together: a month with nine renewals
in it is a month of chasing, and a carer with two documents expiring in the same week cannot be
rostered if one of them is missed.

Documents are counted against the month they expire in, and a carer is counted once for each month
they appear in, so the carer figure is people to chase rather than documents to chase.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind
from rotessa.store import credentials as credential_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential


@dataclass(frozen=True, slots=True)
class CredentialMonth:
    """One month and the documents running out in it."""

    month_start: date
    documents: int
    carers: int
    kinds: tuple[tuple[str, int], ...]

    @property
    def worst_kind(self) -> str | None:
        """The kind with the most documents running out, or None for a quiet month."""
        if not self.kinds:
            return None
        return sorted(self.kinds, key=lambda pair: (-pair[1], pair[0]))[0][0]


@dataclass(frozen=True, slots=True)
class CredentialExpiry:
    """The months of the window and the documents running out in each."""

    months: tuple[CredentialMonth, ...]

    @property
    def documents(self) -> int:
        return sum(month.documents for month in self.months)


def _month_start(day: date) -> date:
    return day.replace(day=1)


def _span(start: date, end: date) -> tuple[date, ...]:
    months: list[date] = []
    cursor = _month_start(start)
    while cursor <= end:
        months.append(cursor)
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(months)


def credential_expiry(database: Database, *, start: date, end: date) -> CredentialExpiry:
    """Which documents run out in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    documents: Sequence[CarerCredential] = credential_store.expiring_between(
        database, start=start, end=end
    )

    months: list[CredentialMonth] = []
    for month in _span(start, end):
        in_month = [
            document
            for document in documents
            if document.expires_on is not None and _month_start(document.expires_on) == month
        ]
        counts: dict[CredentialKind, int] = {}
        for document in in_month:
            counts[document.kind] = counts.get(document.kind, 0) + 1
        months.append(
            CredentialMonth(
                month_start=month,
                documents=len(in_month),
                carers=len({document.carer_id for document in in_month}),
                kinds=tuple(
                    sorted(
                        ((str(kind), count) for kind, count in counts.items()),
                        key=lambda pair: (-pair[1], pair[0]),
                    )
                ),
            )
        )
    return CredentialExpiry(months=tuple(months))
