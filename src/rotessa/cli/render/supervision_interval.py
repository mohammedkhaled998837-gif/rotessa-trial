"""How far apart supervision conversations fall, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_interval import IntervalReport


def supervision_interval_text(report: IntervalReport) -> str:
    """Each carer's conversations, the gap between them and the last one held."""
    body = listing(
        report.carers,
        "No active carers on the books.",
        ["Carer", "Name", "Conversations", "Days apart", "Last held"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.conversations),
            "-" if row.average_gap_days is None else str(row.average_gap_days),
            "-" if row.last_held_on is None else row.last_held_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.conversations} conversations in the window"


def supervision_interval_csv(report: IntervalReport) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "conversations", "average_gap_days", "last_held"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.conversations),
                "" if row.average_gap_days is None else str(row.average_gap_days),
                "" if row.last_held_on is None else row.last_held_on.isoformat(),
            ]
            for row in report.carers
        ],
    )
