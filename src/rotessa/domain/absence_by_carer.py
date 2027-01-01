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

from rotessa.domain.absence_totals import by_carer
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
    rows = [
        CarerAbsence(row.reference, row.spells, row.days)
        for row in by_carer(database, start=start, end=end)
    ]
    return sorted(rows, key=lambda row: (-row.spells, -row.days, row.carer_reference))
