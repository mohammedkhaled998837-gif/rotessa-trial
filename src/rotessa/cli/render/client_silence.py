"""The clients nobody has visited for a while, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_silence import SilentClient


def client_silence_text(rows: Sequence[SilentClient], *, days: int) -> str:
    """Each silent client, the longest silence first."""
    body = listing(
        rows,
        f"Every active client was visited in the last {days} days.",
        ["Client", "Name", "Last visit", "Days"],
        lambda row: [
            row.client_reference,
            row.client_name,
            "never" if row.last_visit_on is None else row.last_visit_on.isoformat(),
            "-" if row.days_since is None else str(row.days_since),
        ],
    )
    never = sum(1 for row in rows if row.never_visited)
    return f"{body}\n  {len(rows)} clients with no visit in {days} days, {never} never visited"


def client_silence_csv(rows: Sequence[SilentClient]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "last_visit", "days_since"],
        [
            [
                row.client_reference,
                row.client_name,
                "" if row.last_visit_on is None else row.last_visit_on.isoformat(),
                "" if row.days_since is None else str(row.days_since),
            ]
            for row in rows
        ],
    )
