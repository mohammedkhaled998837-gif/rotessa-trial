"""Keeping the same carer on the same client, and leaving time to travel.

Two rules that decide which of several eligible carers should take a visit.

**Continuity.** Care is better when it is the same person. When more than one
carer can take a visit, the one who delivered the client's most recent visit is
offered it first, and the choice is recorded so a rota can be audited for how
often continuity was actually kept.

**Travel.** A carer cannot finish a visit at 10:00 in one street and start at
10:00 in another. The gap between two of a carer's visits must be at least the
configured travel time, which is why "back to back" is a setting and not an
assumption baked into the overlap rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from rotessa.store.settings import int_setting


@dataclass(frozen=True, slots=True)
class ContinuityRow:
    """How often one client saw their usual carer."""

    client_reference: str
    visits: int
    with_usual_carer: int

    @property
    def continuity_bp(self) -> int:
        if self.visits == 0:
            return 0
        return round(self.with_usual_carer * 10_000 / self.visits)


def usual_carer(database: Database, *, client_id: str, before: date) -> str | None:
    """The carer who delivered this client's most recent completed visit.

    "Most recent" is strictly before the visit being placed, so a carer cannot
    become the usual carer by having been given the visit currently in hand.
    """
    row = database.query_one(
        "SELECT carer_id FROM visits WHERE client_id = ? AND state = 'completed' "
        "AND carer_id IS NOT NULL AND visit_date < ? "
        "ORDER BY visit_date DESC, window_start_minute DESC LIMIT 1",
        (client_id, before.isoformat()),
    )
    return None if row is None else str(row["carer_id"])


def travel_gap(database: Database) -> int:
    """The configured minimum gap between one carer's visits.

    Read from settings on every call rather than cached, because an agency
    changes it when it changes its patch, and a cached value would keep the old
    rule until the next restart.
    """
    return int_setting(database, "visit.travel_gap_minutes")


def travel_conflict(
    database: Database, *, carer_id: str, day_on: date, visit: Visit, gap_minutes: int
) -> Visit | None:
    """The carer's visit that leaves too little time to reach this one.

    A visit that ends within ``gap_minutes`` of this one starting, or starts
    within ``gap_minutes`` of this one ending, is a travel conflict. Overlaps
    are handled separately and more strictly.
    """
    if gap_minutes < 0:
        raise InputError("travel gap cannot be negative", context={"gap": str(gap_minutes)})
    for existing in visit_store.carer_day(database, carer_id=carer_id, day_on=day_on):
        if existing.id == visit.id:
            continue
        ends_before = existing.window_end_minute + gap_minutes <= visit.window_start_minute
        starts_after = visit.window_end_minute + gap_minutes <= existing.window_start_minute
        if not (ends_before or starts_after):
            return existing
    return None


def continuity_report(database: Database, *, start: date, end: date) -> list[ContinuityRow]:
    """Per client, how many completed visits went to their usual carer.

    The usual carer for each visit is taken from the completed visits before
    it, so the report measures what actually happened rather than what was
    intended.
    """
    completed = visit_store.completed_between(database, start=start, end=end)
    per_client: dict[str, list[Visit]] = {}
    for visit in completed:
        per_client.setdefault(visit.client_id, []).append(visit)
    rows: list[ContinuityRow] = []
    for client_id, visits in sorted(per_client.items()):
        ordered = sorted(visits, key=lambda visit: (visit.visit_date, visit.window_start_minute))
        kept = 0
        for visit in ordered:
            expected = usual_carer(database, client_id=client_id, before=visit.visit_date)
            if expected is not None and expected == visit.carer_id:
                kept += 1
        reference = str(database.scalar("SELECT reference FROM clients WHERE id = ?", (client_id,)))
        rows.append(
            ContinuityRow(
                client_reference=reference,
                visits=len(ordered),
                with_usual_carer=kept,
            )
        )
    return rows
