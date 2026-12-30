"""The return to work conversations with nobody named as having had them.

A return to work interview is the record that somebody sat with a carer after a spell off and asked
how they were. The notes say what was discussed; the name says who did it. Notes with no name are a
conversation the agency cannot attribute: an inspector asks who carried it out and the file cannot
say, and the same carer cannot be sent back to the person they trust.

An absence counts when it was interviewed in the window, the notes are written, and nobody is named.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class AbsenceWithoutInterviewer:
    """One interview with notes and no name against it."""

    carer_reference: str
    kind: str
    starts_on: date
    ended_on: date


@dataclass(frozen=True, slots=True)
class AbsenceNoInterviewer:
    """Every such absence, the earliest first."""

    rows: tuple[AbsenceWithoutInterviewer, ...]
    interviewed: int

    @property
    def absences(self) -> int:
        return len(self.rows)


def absence_no_interviewer(database: Database, *, start: date, end: date) -> AbsenceNoInterviewer:
    """Which absences in the window were interviewed with nobody named."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    interviewed = 0
    rows: list[AbsenceWithoutInterviewer] = []
    for absence in absence_store.between(database, start=start, end=end):
        if not (absence.interview_notes or "").strip():
            continue
        interviewed += 1
        if (absence.interviewed_by or "").strip():
            continue
        rows.append(
            AbsenceWithoutInterviewer(
                carer_reference=carer_store.get(database, absence.carer_id).reference,
                kind=str(absence.kind),
                starts_on=absence.starts_on,
                ended_on=absence.ends_on or absence.starts_on,
            )
        )
    rows.sort(key=lambda row: (row.starts_on, row.carer_reference))
    return AbsenceNoInterviewer(rows=tuple(rows), interviewed=interviewed)
