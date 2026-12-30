"""Migration 3: medication and what actually happened to it.

A care visit is not only time: it is also the medicines a person was given, and
the record of that is the first thing an inspector asks for. The schema keeps
the prescription and the administration apart.

* **A prescription is a standing instruction** - this medicine, this dose, this
  time of day, from this date. It can be stopped, but the row stays.
* **An administration is a fact with a date** - one row per medicine per day,
  saying what happened: given, refused, withheld, or unavailable. The unique
  key makes a second answer for the same day a refusal rather than a silent
  overwrite, because "was it given twice?" must never be ambiguous.
* **The event points at the visit when there was one**, and always at the
  client, so a dose recorded outside a visit still belongs to somebody.
"""

from __future__ import annotations

MIGRATION_3_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE medications (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        name TEXT NOT NULL,
        dose TEXT NOT NULL,
        route TEXT NOT NULL CHECK (route IN ('oral', 'topical', 'inhaled', 'injection', 'other')),
        due_minute INTEGER NOT NULL CHECK (due_minute >= 0 AND due_minute < 1440),
        starts_on TEXT NOT NULL,
        ends_on TEXT,
        instructions TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL CHECK (status IN ('active', 'stopped')),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX medications_by_client ON medications (client_id, status)
    """,
    """
    CREATE TABLE medication_events (
        id TEXT PRIMARY KEY,
        medication_id TEXT NOT NULL REFERENCES medications(id),
        client_id TEXT NOT NULL REFERENCES clients(id),
        visit_id TEXT REFERENCES visits(id),
        due_on TEXT NOT NULL,
        outcome TEXT NOT NULL CHECK (outcome IN ('given', 'refused', 'withheld', 'unavailable')),
        note TEXT NOT NULL DEFAULT '',
        recorded_at TEXT NOT NULL,
        recorded_by TEXT NOT NULL,
        UNIQUE (medication_id, due_on)
    )
    """,
    """
    CREATE INDEX medication_events_by_day ON medication_events (due_on)
    """,
)
