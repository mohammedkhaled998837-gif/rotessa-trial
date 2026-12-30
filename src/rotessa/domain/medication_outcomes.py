"""What happened to the doses that were due, and how often a client refused one.

The medication gaps report says which doses nobody answered for. This says what the answers were:
a refusal is a clinical decision and a miss is a failure, and both are recorded against the same
dose in the same way, so the mix only appears when the outcomes are counted apart.

Every dose counted here has an outcome recorded against it. A dose with nothing recorded is a gap,
and the medication gaps report is where that belongs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import medication as medication_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class OutcomeCount:
    """One outcome, the doses it covers and the share of the window it is."""

    outcome: str
    doses: int

    def share_bp(self, *, total: int) -> int:
        """The share of the recorded doses this outcome covers, in basis points."""
        if total <= 0:
            return 0
        return round(self.doses * 10_000 / total)


@dataclass(frozen=True, slots=True)
class MedicationOutcomes:
    """Every outcome recorded in the window, the most doses first."""

    rows: tuple[OutcomeCount, ...]

    @property
    def doses(self) -> int:
        return sum(row.doses for row in self.rows)

    def doses_for(self, outcome: str) -> int:
        """How many doses ended in one outcome."""
        return next((row.doses for row in self.rows if row.outcome == outcome), 0)


def medication_outcomes(database: Database, *, start: date, end: date) -> MedicationOutcomes:
    """What the doses due in the window came to, by outcome."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, int] = {}
    for event in medication_store.events_between(database, start=start, end=end):
        outcome = str(event.outcome)
        counted[outcome] = counted.get(outcome, 0) + 1
    rows = [OutcomeCount(outcome=outcome, doses=doses) for outcome, doses in counted.items()]
    return MedicationOutcomes(rows=tuple(sorted(rows, key=lambda row: (-row.doses, row.outcome))))
