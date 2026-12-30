"""How long after a visit its note was written, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.note_lag import NoteLag


def _days(days: int | None) -> str:
    """A wait that never happened is a dash rather than a zero."""
    return "-" if days is None else f"{days} days"


def note_lag_text(report: NoteLag) -> str:
    """Each carer's completed visits, the notes written and how late they were."""
    body = listing(
        report.rows,
        "No care was completed in the window.",
        ["Carer", "Visits", "Noted", "Same day", "Late", "Middle", "Worst"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            str(row.visits),
            str(row.noted),
            str(row.same_day),
            str(row.late),
            _days(row.median_days),
            _days(row.worst_days),
        ],
    )
    return (
        f"{body}\n  {report.late} of {report.visits} visits were noted more than a day later, "
        f"and {report.missing} have no note at all"
    )


def note_lag_csv(report: NoteLag) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "visits",
            "noted",
            "missing",
            "same_day",
            "late",
            "median_days",
            "worst_days",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.visits),
                str(row.noted),
                str(row.missing),
                str(row.same_day),
                str(row.late),
                "" if row.median_days is None else str(row.median_days),
                "" if row.worst_days is None else str(row.worst_days),
            ]
            for row in report.rows
        ],
    )
