"""How long after a carer comes back the return-to-work conversation happens.

The absence report says who is away now and which absences still owe an interview. It says nothing
about the ones that were held, and a conversation held three weeks after the return is a
conversation about a memory rather than about what happened.

The lag runs from the day the absence ended to the day the interview was held. An absence that has
not ended has no interview to have, and one that ended with nothing recorded is counted apart rather
than as a lag of zero.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from statistics import median

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class InterviewLag:
    """One absence that ended, and the interview held after it."""

    carer_reference: str
    carer_name: str
    kind: str
    ends_on: date
    interviewed_on: date | None

    @property
    def days(self) -> int | None:
        """Days from the return to the interview, or None when none was held."""
        if self.interviewed_on is None:
            return None
        return max((self.interviewed_on - self.ends_on).days, 0)


@dataclass(frozen=True, slots=True)
class AbsenceInterviewLag:
    """Every absence that ended in the window, the slowest interview first."""

    rows: tuple[InterviewLag, ...]

    @property
    def owing(self) -> tuple[InterviewLag, ...]:
        """The absences that ended with no interview recorded."""
        return tuple(row for row in self.rows if row.interviewed_on is None)

    @property
    def median_days(self) -> int | None:
        """The middle wait of the interviews that were held, or None when none were."""
        held = [row.days for row in self.rows if row.days is not None]
        if not held:
            return None
        return round(median(held))


def absence_interview_lag(database: Database, *, start: date, end: date) -> AbsenceInterviewLag:
    """How long after each return the interview was held."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[InterviewLag] = []
    for absence in absence_store.between(database, start=start, end=end):
        if absence.ends_on is None or not start <= absence.ends_on <= end:
            continue
        carer = carer_store.get(database, absence.carer_id)
        rows.append(
            InterviewLag(
                carer_reference=carer.reference,
                carer_name=carer.name,
                kind=str(absence.kind),
                ends_on=absence.ends_on,
                interviewed_on=absence.return_to_work_on,
            )
        )
    return AbsenceInterviewLag(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (row.days is None, -(row.days or 0), row.carer_reference),
            )
        )
    )
