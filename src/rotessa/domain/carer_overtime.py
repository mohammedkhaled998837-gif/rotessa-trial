"""Which carers were rostered past their contracted hours.

The carer contracts report says what each carer is contracted for and the carer hours share report
says how the hours split. Neither says who is over: a carer three weeks over contract is a cost the
agency did not plan and a carer heading for a resignation, and a share of the hours hides it.

Hours are the visits booked to the carer in the window, read against the contract scaled to the
window's weeks, and only the carers over their contract are listed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import CarerStatus
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OverCarer:
    """One carer booked past their contract."""

    carer_reference: str
    booked_minutes: int
    contracted_minutes: int

    @property
    def over_minutes(self) -> int:
        return self.booked_minutes - self.contracted_minutes

    @property
    def over_share(self) -> float | None:
        """How far over the contract the booking is, as a share of it."""
        if self.contracted_minutes == 0:
            return None
        return self.over_minutes / self.contracted_minutes


@dataclass(frozen=True, slots=True)
class CarerOvertime:
    """The carers over their contract, the furthest over first."""

    weeks: int
    rows: tuple[OverCarer, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def over_minutes(self) -> int:
        return sum(row.over_minutes for row in self.rows)


def carer_overtime(database: Database, *, start: date, end: date) -> CarerOvertime:
    """Which carers are booked past their contracted hours in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days = (end - start).days + 1
    weeks = max(1, -(-days // 7))
    booked = visit_store.committed_minutes_by_carer(database, start=start, end=end)
    contracts = {
        carer.id: carer.contracted_minutes_per_week
        for carer in carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    }

    rows: list[OverCarer] = []
    for carer_id, minutes in booked.items():
        per_week = contracts.get(carer_id)
        if per_week is None:
            continue
        contracted = per_week * weeks
        if minutes <= contracted:
            continue
        rows.append(
            OverCarer(
                carer_reference=carer_store.get(database, carer_id).reference,
                booked_minutes=minutes,
                contracted_minutes=contracted,
            )
        )
    rows.sort(key=lambda row: (-row.over_minutes, row.carer_reference))
    return CarerOvertime(weeks=weeks, rows=tuple(rows))
