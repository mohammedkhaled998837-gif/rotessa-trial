"""Migration 15: how a carer gets in, and what is waiting on the other side.

A rota tells a carer which door and when. It does not tell them the key safe is
behind the bin store, that the dog is friendly but will not let go of a sleeve,
or that the front door sticks in the damp. Every agency keeps that somewhere,
and if it is not in the tool the carer rings the office from the doorstep.

The notes are free text on purpose: what a carer needs at the door is a sentence
in the words the family used, not a taxonomy of door types.
"""

from __future__ import annotations

MIGRATION_15_STATEMENTS: tuple[str, ...] = (
    "ALTER TABLE clients ADD COLUMN access_notes TEXT NOT NULL DEFAULT ''",
    "ALTER TABLE clients ADD COLUMN pets TEXT NOT NULL DEFAULT ''",
)
