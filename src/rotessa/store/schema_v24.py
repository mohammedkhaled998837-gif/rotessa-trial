"""Migration 24: medicine that came back, and where it went.

A stopped prescription leaves stock behind. Somebody has to take it to the
pharmacy, hand it back to the family, or put it in the disposal bin, and an
inspection asks for that trail: how much, why, who took it, and how it was
disposed of. Nothing in the tool held it, so the answer lived in a carrier bag
in the office.

The row is the trail, not the stock: a return is recorded once, against the
medicine it came from, with the name of the person who received it.
"""

from __future__ import annotations

MIGRATION_24_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE medicine_returns (
        id TEXT PRIMARY KEY,
        client_id TEXT NOT NULL REFERENCES clients(id),
        medication_id TEXT REFERENCES medications(id),
        medicine TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        unit TEXT NOT NULL DEFAULT 'tablets',
        returned_on TEXT NOT NULL,
        reason TEXT NOT NULL,
        received_by TEXT NOT NULL,
        method TEXT NOT NULL,
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL
    )
    """,
    "CREATE INDEX medicine_returns_by_client ON medicine_returns (client_id, returned_on)",
    "CREATE INDEX medicine_returns_by_date ON medicine_returns (returned_on)",
)
