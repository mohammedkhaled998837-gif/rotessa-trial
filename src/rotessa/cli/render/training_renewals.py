"""The certificates that fall due soon, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_renewals import Renewal


def training_renewals_text(rows: Sequence[Renewal], days: int) -> str:
    """Each certificate due with the days it has left."""
    body = listing(
        rows,
        f"No certificate lapses in the next {days} days.",
        ["Carer", "Name", "Course", "Lapses", "Days left"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.course,
            row.expires_on.isoformat(),
            str(row.days_left),
        ],
    )
    return f"{body}\n  {len(rows)} certificate(s) to book"


def training_renewals_csv(rows: Sequence[Renewal]) -> str:
    """The same rows as a file, one certificate each."""
    return csv_text(
        ["carer", "name", "course", "expires_on", "days_left"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.course,
                row.expires_on.isoformat(),
                str(row.days_left),
            ]
            for row in rows
        ],
    )
