"""The training renewed only after the old certificate had run out.

A renewal is meant to land before the certificate it replaces expires, so the carer is never out
of date. When it lands after, there is a gap: for those days the carer was working on training the
file says had lapsed, and nobody was told. The gap is the number an inspection asks for, and each
certificate on its own looks fine.

A record counts when it was completed in the window and the certificate it replaced had already
expired before that day.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class LateRenewal:
    """One course renewed after the previous certificate had run out."""

    carer_reference: str
    course: str
    expired_on: date
    renewed_on: date

    @property
    def gap_days(self) -> int:
        return (self.renewed_on - self.expired_on).days


@dataclass(frozen=True, slots=True)
class TrainingRenewedLate:
    """Every such renewal, the earliest first."""

    rows: tuple[LateRenewal, ...]
    renewals: int

    @property
    def late(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})

    @property
    def gap_days(self) -> int:
        return sum(row.gap_days for row in self.rows)


def training_renewed_late(database: Database, *, start: date, end: date) -> TrainingRenewedLate:
    """Which courses were renewed only after the old certificate expired."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    completed = training_store.between(database, start=start, end=end)
    history: dict[str, list[tuple[str, date, date | None]]] = {}
    rows: list[LateRenewal] = []
    for record in completed:
        key = record.carer_id
        if key not in history:
            history[key] = [
                (str(entry.course), entry.completed_on, entry.expires_on)
                for entry in training_store.for_carer(database, record.carer_id)
            ]
        previous = [
            (day, expires)
            for course, day, expires in history[key]
            if course == str(record.course) and day < record.completed_on
        ]
        if not previous:
            continue
        _, expires_on = max(previous)
        if expires_on is None or expires_on >= record.completed_on:
            continue
        rows.append(
            LateRenewal(
                carer_reference=carer_store.get(database, record.carer_id).reference,
                course=str(record.course),
                expired_on=expires_on,
                renewed_on=record.completed_on,
            )
        )
    rows.sort(key=lambda row: (row.renewed_on, row.carer_reference, row.course))
    return TrainingRenewedLate(rows=tuple(rows), renewals=len(completed))
