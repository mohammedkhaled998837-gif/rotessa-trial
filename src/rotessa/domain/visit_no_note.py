"""Which carers finished visits without writing down what happened.

The notes report counts what was written and the visit overruns report says where the time went.
Neither says who is not writing: a carer who completes every visit and notes none is a care record
that cannot answer a family's question, and a count of notes hides it.

A visit counts when it was completed in the window and carries no outcome note, read per carer so
the share is of that carer's own completed visits.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class SilentCarer:
    """One carer and the visits they finished without a note."""

    carer_reference: str
    without_note: int
    completed: int

    @property
    def share(self) -> float | None:
        """The share of the carer's completed visits that carry no note."""
        if self.completed == 0:
            return None
        return self.without_note / self.completed


@dataclass(frozen=True, slots=True)
class VisitNoNote:
    """Every carer with a visit left un-noted, the worst share first."""

    rows: tuple[SilentCarer, ...]

    @property
    def without_note(self) -> int:
        return sum(row.without_note for row in self.rows)

    @property
    def carers(self) -> int:
        return len(self.rows)


def visit_no_note(database: Database, *, start: date, end: date) -> VisitNoNote:
    """Which carers completed visits in the window without writing a note."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits: Sequence[Visit] = visit_store.completed_between(database, start=start, end=end)

    completed: dict[str, int] = {}
    silent: dict[str, int] = {}
    for visit in visits:
        if visit.carer_id is None:
            continue
        completed[visit.carer_id] = completed.get(visit.carer_id, 0) + 1
        note = (visit.outcome_note or "").strip()
        if not note:
            silent[visit.carer_id] = silent.get(visit.carer_id, 0) + 1

    rows = [
        SilentCarer(
            carer_reference=carer_store.get(database, carer_id).reference,
            without_note=count,
            completed=completed[carer_id],
        )
        for carer_id, count in silent.items()
    ]
    rows.sort(key=lambda row: (-(row.share or 0.0), -row.without_note, row.carer_reference))
    return VisitNoNote(rows=tuple(rows))
