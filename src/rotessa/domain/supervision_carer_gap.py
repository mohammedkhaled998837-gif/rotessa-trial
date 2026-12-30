"""How long each carer waited between supervisions, named per carer.

The supervision gap report gives the month's average and the overdue report names who is late now.
Neither names the carer whose waits are longest: one seen every ten weeks is a carer nobody is
supporting, and a team average of four weeks hides them.

Gaps are measured between two supervisions of the same carer, and a carer with one supervision in
the window has no gap to measure and is listed with none.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class CarerGap:
    """One carer and the waits between their supervisions."""

    carer_reference: str
    held: int
    gaps: int
    gap_days: int
    longest_gap: int

    @property
    def mean_gap(self) -> float | None:
        """How long the carer's waits were, on average, in days."""
        if self.gaps == 0:
            return None
        return self.gap_days / self.gaps


@dataclass(frozen=True, slots=True)
class SupervisionCarerGap:
    """Every carer seen in the window, the longest average wait first."""

    rows: tuple[CarerGap, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def longest_gap(self) -> int:
        return max((row.longest_gap for row in self.rows), default=0)


def supervision_carer_gap(
    database: Database, *, start: date, end: date, lookback_days: int = 366
) -> SupervisionCarerGap:
    """How long each carer waited between supervisions in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    records: Sequence[Supervision] = supervision_store.between(
        database, start=start - timedelta(days=lookback_days), end=end
    )

    held: dict[str, list[date]] = {}
    for record in records:
        held.setdefault(record.carer_id, []).append(record.held_on)

    rows: list[CarerGap] = []
    for carer_id, days in held.items():
        ordered = sorted(days)
        in_window = [day for day in ordered if start <= day <= end]
        if not in_window:
            continue
        gaps = [
            (later - earlier).days for earlier, later in pairwise(ordered) if start <= later <= end
        ]
        rows.append(
            CarerGap(
                carer_reference=carer_store.get(database, carer_id).reference,
                held=len(in_window),
                gaps=len(gaps),
                gap_days=sum(gaps),
                longest_gap=max(gaps, default=0),
            )
        )
    rows.sort(key=lambda row: (-(row.mean_gap or 0.0), row.carer_reference))
    return SupervisionCarerGap(rows=tuple(rows))
