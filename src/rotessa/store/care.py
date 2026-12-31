"""Delivered care as dated movements, for reports that set it beside money.

A visit row holds the latest minutes. These rows also say what a closed month
showed before a later correction.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.money import round_half_away
from rotessa.store import visits
from rotessa.store.database import Database
from rotessa.store.deliveries import EDITS
from rotessa.store.records import Visit


@dataclass(frozen=True, slots=True)
class CareMovement:
    """One delivery or adjustment, retaining the visit date for rate lookup."""

    visit: Visit
    day_on: date
    before: int
    after: int

    @property
    def minutes(self) -> int:
        return self.after - self.before

    def value_at(self, hourly_cents: int) -> int:
        """Reverse the original rounded value before pricing the corrected minutes."""
        return round_half_away(self.after * hourly_cents, 60) - round_half_away(
            self.before * hourly_cents, 60
        )


def care_movements(database: Database, *, start: date, end: date) -> list[CareMovement]:
    """Delivered care for comparisons against billing and pay.

    Before the first bill or run, edits fix the delivery itself. Once a bill
    or run has been withdrawn, its original minutes stay on the visit day.
    Audit order distinguishes edits and withdrawals even on the same day.
    Invoice and pay builders continue to read the current completed visit.
    """
    rows = database.query_all(
        EDITS
        + """, entries AS (
            SELECT v.id AS visit_id, v.visit_date AS posted, 0 AS prior,
                   coalesce((SELECT prior FROM edits WHERE visit_id = v.id ORDER BY id LIMIT 1),
                            v.minutes_delivered, v.duration_minutes) AS corrected
            FROM visits v WHERE v.state = 'completed' AND v.visit_date BETWEEN ?1 AND ?2
            UNION ALL
            SELECT visit_id, posted, prior, corrected FROM edits WHERE posted BETWEEN ?1 AND ?2
        )
        SELECT v.*, e.posted, e.prior, e.corrected
        FROM entries e JOIN visits v ON v.id = e.visit_id
        ORDER BY e.posted, v.window_start_minute, v.id
        """,
        (start.isoformat(), end.isoformat()),
    )
    return [
        CareMovement(
            visits.to_record(row), date.fromisoformat(row["posted"]), row["prior"], row["corrected"]
        )
        for row in rows
    ]
