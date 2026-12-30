"""The absences recorded without saying why.

An absence is a period a carer did not work, and the reason is what makes it readable
afterwards: sick, a family emergency, an unauthorised day off. The reason is optional on the
record, so an absence can sit in the file with nothing beside it, and the reports that count
kinds of absence count it as nothing.

An absence counts when it starts in the window and carries no reason.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class AbsenceWithoutReason:
    """One absence with nothing said about it."""

    carer_reference: str
    carer_name: str
    kind: str
    starts_on: date
    ends_on: date | None


@dataclass(frozen=True, slots=True)
class AbsenceNoReason:
    """Every unexplained absence, the oldest first."""

    rows: tuple[AbsenceWithoutReason, ...]

    @property
    def absences(self) -> int:
        return len(self.rows)


def absence_no_reason(database: Database, *, start: date, end: date) -> AbsenceNoReason:
    """Which absences starting in the window carry no reason."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[AbsenceWithoutReason] = []
    for absence in absence_store.between(database, start=start, end=end):
        if absence.reason.strip():
            continue
        carer = carer_store.get(database, absence.carer_id)
        rows.append(
            AbsenceWithoutReason(
                carer_reference=carer.reference,
                carer_name=carer.name,
                kind=str(absence.kind),
                starts_on=absence.starts_on,
                ends_on=absence.ends_on,
            )
        )
    rows.sort(key=lambda row: (row.starts_on, row.carer_reference))
    return AbsenceNoReason(rows=tuple(rows))
