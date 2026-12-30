"""The supervisions held with a carer while they were away.

A supervision is a conversation with a carer who is at work: it is how the agency knows they are
alright and their practice is being looked at. A session recorded on a day the carer was signed off
sick, or on leave, is a record of a conversation that cannot have happened that day. Sometimes it is
a date keyed wrong; sometimes the supervision was never held and the record was written to close the
gap.

A session counts when it was held in the window and its day falls inside an absence on that carer.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionDuringAbsence:
    """One session recorded inside a spell off."""

    supervision_id: str
    carer_reference: str
    held_on: date
    kind: str
    absence_start: date
    absence_end: date
    absence_kind: str


@dataclass(frozen=True, slots=True)
class SupervisionDuringAbsenceReport:
    """Every such session, the earliest first."""

    rows: tuple[SupervisionDuringAbsence, ...]

    @property
    def sessions(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def supervision_during_absence(
    database: Database, *, start: date, end: date
) -> SupervisionDuringAbsenceReport:
    """Which supervisions were held on a day the carer was away."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    absences: dict[str, list[tuple[date, date, str]]] = {}
    rows: list[SupervisionDuringAbsence] = []
    for session in supervision_store.between(database, start=start, end=end):
        spells = absences.get(session.carer_id)
        if spells is None:
            spells = []
            for absence in absence_store.for_carer(database, session.carer_id):
                spells.append(
                    (
                        absence.starts_on,
                        absence.ends_on or date.max,
                        str(absence.kind),
                    )
                )
            absences[session.carer_id] = spells
        for starts_on, ends_on, kind in spells:
            if not starts_on <= session.held_on <= ends_on:
                continue
            rows.append(
                SupervisionDuringAbsence(
                    supervision_id=session.id,
                    carer_reference=carer_store.get(database, session.carer_id).reference,
                    held_on=session.held_on,
                    kind=str(session.kind),
                    absence_start=starts_on,
                    absence_end=ends_on if ends_on != date.max else session.held_on,
                    absence_kind=kind,
                )
            )
            break
    rows.sort(key=lambda row: (row.held_on, row.carer_reference))
    return SupervisionDuringAbsenceReport(rows=tuple(rows))
