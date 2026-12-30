"""The doses nobody answered for, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_gaps import DoseGap


def medication_gaps_text(rows: Sequence[DoseGap], on: str) -> str:
    """Each unanswered dose with the time it was due."""
    body = listing(
        rows,
        f"No dose was left unanswered on {on}.",
        ["Due", "Client", "Medicine"],
        lambda row: [row.due_at, row.client_reference, row.medication],
    )
    return f"{body}\n  {len(rows)} dose(s) to answer for"


def medication_gaps_csv(rows: Sequence[DoseGap]) -> str:
    """The same rows as a file, one dose each."""
    return csv_text(
        ["due_at", "client", "medicine"],
        [[row.due_at, row.client_reference, row.medication] for row in rows],
    )
