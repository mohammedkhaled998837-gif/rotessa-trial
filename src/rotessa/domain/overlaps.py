"""Visits one carer is booked on at the same time.

The rota is built a visit at a time, so two visits can land on the same carer with windows that
overlap. The carer cannot be in both: one of them starts late or is missed, and both are paid
for. Nothing else in the records says so - each visit looks right on its own, the pay run adds
up the minutes it is given, and the invoice bills what was booked.

The pairs are read from the booked windows, because that is what the carer was told to do, and
only in the states where somebody was expected: a planned visit nobody is on is a gap in the
rota rather than a clash.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit, format_minute

#: The states in which somebody was expected at the door, so the window is theirs to keep.
EXPECTED_STATES = (
    VisitState.ASSIGNED,
    VisitState.IN_PROGRESS,
    VisitState.COMPLETED,
    VisitState.MISSED,
)


@dataclass(frozen=True, slots=True)
class Overlap:
    """Two visits one carer cannot both be at, and the minutes they share."""

    carer_reference: str
    carer_name: str
    day: date
    first_client: str
    first_window: str
    second_client: str
    second_window: str
    minutes: int
    pay_cents: int


@dataclass(frozen=True, slots=True)
class Overlaps:
    """Every clash in the window, the longest first."""

    rows: tuple[Overlap, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def pay_cents(self) -> int:
        return sum(row.pay_cents for row in self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def overlaps(database: Database, *, start: date, end: date) -> Overlaps:
    """Every pair of visits one carer was booked on at the same time."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    by_day: dict[tuple[str, date], list[Visit]] = {}
    for visit in visit_store.between(database, start=start, end=end, states=EXPECTED_STATES):
        if visit.carer_id is None:
            continue
        by_day.setdefault((visit.carer_id, visit.visit_date), []).append(visit)
    names: dict[str, tuple[str, str]] = {}
    clients: dict[str, str] = {}
    rows: list[Overlap] = []
    for (carer_id, day_on), visits in by_day.items():
        ordered = sorted(
            visits, key=lambda visit: (visit.window_start_minute, visit.window_end_minute)
        )
        clashes = [
            (first, second, first.window_end_minute - second.window_start_minute)
            for first, second in pairwise(ordered)
            if second.window_start_minute < first.window_end_minute
        ]
        if not clashes:
            continue
        if carer_id not in names:
            carer = carer_store.get(database, carer_id)
            names[carer_id] = (carer.reference, carer.name)
        rate = rate_store.rate_on(
            database,
            rate_store.CARER_SCHEDULE,
            carer_id,
            day_on,
            fallback_cents=carer_store.get(database, carer_id).pay_rate_cents,
        )
        for first, second, minutes in clashes:
            rows.append(
                Overlap(
                    carer_reference=names[carer_id][0],
                    carer_name=names[carer_id][1],
                    day=day_on,
                    first_client=_client(database, clients, first.client_id),
                    first_window=_window(first),
                    second_client=_client(database, clients, second.client_id),
                    second_window=_window(second),
                    minutes=minutes,
                    pay_cents=round_half_away(minutes * rate, 60),
                )
            )
    return Overlaps(
        rows=tuple(sorted(rows, key=lambda row: (-row.minutes, row.day, row.carer_reference)))
    )


def _client(database: Database, known: dict[str, str], client_id: str) -> str:
    """The client's reference, read once per client."""
    reference = known.get(client_id)
    if reference is None:
        reference = party_store.get_client(database, client_id).reference
        known[client_id] = reference
    return reference


def _window(visit: Visit) -> str:
    return f"{format_minute(visit.window_start_minute)}-{format_minute(visit.window_end_minute)}"
