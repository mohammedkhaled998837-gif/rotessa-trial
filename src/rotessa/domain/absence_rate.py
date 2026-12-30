"""How much of a carer's own working time they were away for.

A days-lost figure says how much absence there was; it does not say whose it was, and it
cannot compare a carer who works four days a week with one who works six. The rate does:
the days a carer was away against the days they were on the rota, so a full-timer with ten
days off and a part-timer with ten days off read differently, as they should.

The days rostered are the days the carer had a visit in their diary, which is what the
agency actually asked of them, and not their contract. A carer with nothing rostered has no
rate to give, and is shown with none rather than with a perfect one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus, VisitState
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: The states in which the visit was somebody's to work, so the day was a working day.
ROSTERED_STATES = (
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


@dataclass(frozen=True, slots=True)
class CarerAbsenceRate:
    """One carer's days lost against the days the rota asked of them."""

    carer_reference: str
    carer_name: str
    rostered_days: int
    lost_days: int

    @property
    def rate_bp(self) -> int | None:
        """The share of the carer's working days that were lost, in basis points."""
        expected = self.rostered_days + self.lost_days
        if expected == 0:
            return None
        return round(self.lost_days * 10_000 / expected)


@dataclass(frozen=True, slots=True)
class AbsenceRateReport:
    """A window's absence rates, the highest first, with the carers who had none."""

    carers: tuple[CarerAbsenceRate, ...]

    @property
    def lost_days(self) -> int:
        return sum(row.lost_days for row in self.carers)


def absence_rate(database: Database, *, start: date, end: date) -> AbsenceRateReport:
    """Each active carer's absence rate in the window, highest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rostered: dict[str, set[date]] = {}
    for visit in visit_store.between(database, start=start, end=end, states=ROSTERED_STATES):
        if visit.carer_id is None:
            continue
        rostered.setdefault(visit.carer_id, set()).add(visit.visit_date)
    lost: dict[str, int] = {}
    for absence in absence_store.between(database, start=start, end=end):
        first = max(absence.starts_on, start)
        last = min(absence.ends_on or end, end)
        if last < first:
            continue
        lost[absence.carer_id] = lost.get(absence.carer_id, 0) + (last - first).days + 1
    rows: list[CarerAbsenceRate] = []
    for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE):
        rows.append(
            CarerAbsenceRate(
                carer_reference=carer.reference,
                carer_name=carer.name,
                rostered_days=len(rostered.get(carer.id, set())),
                lost_days=lost.get(carer.id, 0),
            )
        )
    return AbsenceRateReport(
        carers=tuple(
            sorted(
                rows,
                key=lambda row: (
                    -100_000 if row.rate_bp is None else -row.rate_bp,
                    row.carer_reference,
                ),
            )
        )
    )
