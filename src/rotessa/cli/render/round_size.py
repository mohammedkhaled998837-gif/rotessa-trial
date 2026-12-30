"""How many visits make up a carer's day, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.round_size import CarerRound


def round_size_text(rows: Sequence[CarerRound]) -> str:
    """Each carer's days, visits and the shape of a round."""
    body = listing(
        rows,
        "No carer worked in the window.",
        ["Carer", "Days", "Visits", "Visits a day", "Minutes a visit"],
        lambda row: [
            row.carer_reference,
            str(row.days),
            str(row.visits),
            str(row.visits_a_day),
            str(row.minutes_a_visit),
        ],
    )
    visits = sum(row.visits for row in rows)
    days = sum(row.days for row in rows)
    return f"{body}\n  {visits} visits across {days} working days"


def round_size_csv(rows: Sequence[CarerRound]) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "days", "visits", "visits_a_day", "minutes_a_visit"],
        [
            [
                row.carer_reference,
                str(row.days),
                str(row.visits),
                str(row.visits_a_day),
                str(row.minutes_a_visit),
            ]
            for row in rows
        ],
    )
