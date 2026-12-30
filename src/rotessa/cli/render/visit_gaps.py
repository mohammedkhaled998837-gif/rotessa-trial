"""The time between visits, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_gaps import CarerGaps, GapReport


def visit_gaps_text(report: GapReport) -> str:
    """Each carer's days, visits and the time between them, the widest first."""
    body = listing(
        report.carers,
        "No carer had two visits in a day in the window.",
        ["Carer", "Days", "Visits", "Gap minutes", "Gap a day"],
        lambda row: [
            row.carer_reference,
            str(row.days),
            str(row.visits),
            str(row.gap_minutes),
            str(row.average_gap_minutes),
        ],
    )
    return f"{body}\n  {report.gap_minutes} minutes between visits across {report.visits} visits"


def visit_gaps_csv(rows: Sequence[CarerGaps]) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "days", "visits", "gap_minutes", "average_gap_minutes"],
        [
            [
                row.carer_reference,
                str(row.days),
                str(row.visits),
                str(row.gap_minutes),
                str(row.average_gap_minutes),
            ]
            for row in rows
        ],
    )
