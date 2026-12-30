"""Who has been away, how often, and for how long.

The absence report reads the reasons across the team, which is what a manager takes to a
return-to-work conversation. A pattern is a person's, though: three short spells in a
quarter is a different problem from one long one, and it is the person a supervisor has to
sit down with. The spells are counted as the stretches that touched the window, and the
days are only the days inside it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import absences as absence_store
from rotessa.store import carers as carer_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class CarerAbsence:
    """One carer's spells in the window, and the days they cost inside it."""

    carer_reference: str
    spells: int
    days: int

    @property
    def average_spell_days(self) -> int:
        """How long one spell lasted, on average, in whole days."""
        if self.spells == 0:
            return 0
        return self.days // self.spells


def absence_by_carer(database: Database, *, start: date, end: date) -> list[CarerAbsence]:
    """Every carer who was away in the window, the most spells first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[str, list[int]] = {}
    for absence in absence_store.between(database, start=start, end=end):
        first = max(absence.starts_on, start)
        last = min(absence.ends_on or end, end)
        if last < first:
            continue
        entry = totals.setdefault(absence.carer_id, [0, 0])
        entry[0] += 1
        entry[1] += (last - first).days + 1
    rows = []
    for carer_id, counts in totals.items():
        carer = carer_store.get(database, carer_id)
        rows.append(CarerAbsence(carer_reference=carer.reference, spells=counts[0], days=counts[1]))
    return sorted(rows, key=lambda row: (-row.spells, -row.days, row.carer_reference))
