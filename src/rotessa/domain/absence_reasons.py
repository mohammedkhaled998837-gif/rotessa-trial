"""Why carers are away, and how much of the rota it costs.

An absence report says who is away now and who still owes a return-to-work conversation,
which is what a coordinator needs on a Monday. The reasons are the pattern behind it: a
team whose sickness days are climbing has a rota problem before it has a staffing crisis,
and a team where everything is recorded as "other" has a recording problem.

Days are counted as the days of the window an absence actually covered, so an absence that
started before the window or has not ended yet is counted for the part that falls inside.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences as absence_store
from rotessa.store.database import Database

#: The kinds in the order the report reads them, whatever the window held.
KINDS = (
    AbsenceKind.SICKNESS,
    AbsenceKind.INJURY,
    AbsenceKind.COMPASSIONATE,
    AbsenceKind.UNPAID,
    AbsenceKind.OTHER,
)

#: What an absence with nothing written in its reason column is called.
NO_REASON = "no reason recorded"


@dataclass(frozen=True, slots=True)
class KindDays:
    """One kind of absence, the stretches it took, and the days inside the window."""

    kind: str
    absences: int
    days: int
    carers: int


@dataclass(frozen=True, slots=True)
class ReasonDays:
    """One recorded reason, and the days it cost inside the window."""

    reason: str
    absences: int
    days: int


@dataclass(frozen=True, slots=True)
class AbsenceReport:
    """A window's absence: the days it cost, split by kind and by the reason given."""

    days: int
    absences: int
    carers: int
    kinds: tuple[KindDays, ...]
    reasons: tuple[ReasonDays, ...]


def _days_inside(starts_on: date, ends_on: date | None, *, start: date, end: date) -> int:
    """The days of an absence that fall inside the window, counting both ends."""
    first = max(starts_on, start)
    last = min(ends_on or end, end)
    if last < first:
        return 0
    return (last - first).days + 1


def absence_report(database: Database, *, start: date, end: date) -> AbsenceReport:
    """Every absence that touched the window, counted by kind and by reason."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    kinds: dict[str, list[int]] = {str(kind): [0, 0, 0] for kind in KINDS}
    reasons: dict[str, list[int]] = {}
    carers: set[str] = set()
    total_days = 0
    total_absences = 0
    for absence in absence_store.between(database, start=start, end=end):
        days = _days_inside(absence.starts_on, absence.ends_on, start=start, end=end)
        if days == 0:
            continue
        entry = kinds.setdefault(str(absence.kind), [0, 0, 0])
        entry[0] += 1
        entry[1] += days
        reason = absence.reason.strip() or NO_REASON
        reason_entry = reasons.setdefault(reason, [0, 0])
        reason_entry[0] += 1
        reason_entry[1] += days
        if absence.carer_id not in carers:
            carers.add(absence.carer_id)
            entry[2] += 1
        total_days += days
        total_absences += 1
    return AbsenceReport(
        days=total_days,
        absences=total_absences,
        carers=len(carers),
        kinds=tuple(
            KindDays(kind=kind, absences=counts[0], days=counts[1], carers=counts[2])
            for kind, counts in sorted(kinds.items(), key=lambda item: (-item[1][1], item[0]))
        ),
        reasons=tuple(
            ReasonDays(reason=reason, absences=counts[0], days=counts[1])
            for reason, counts in sorted(reasons.items(), key=lambda item: (-item[1][1], item[0]))
        ),
    )
