"""How long after a return the interview happens, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_interview_lag import AbsenceInterviewLag


def _days(days: int | None) -> str:
    """An interview that was not held is a dash rather than a zero."""
    return "-" if days is None else str(days)


def absence_interview_lag_text(report: AbsenceInterviewLag) -> str:
    """Each absence that ended, and the interview held after it."""
    body = listing(
        report.rows,
        "No absence ended in the window.",
        ["Carer", "Kind", "Back on", "Interview", "Days"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            row.kind,
            row.ends_on.isoformat(),
            "-" if row.interviewed_on is None else row.interviewed_on.isoformat(),
            _days(row.days),
        ],
    )
    return (
        f"{body}\n  {len(report.owing)} absences ended owing an interview, "
        f"and the ones held took {_days(report.median_days)} days in the middle"
    )


def absence_interview_lag_csv(report: AbsenceInterviewLag) -> str:
    """The same rows as a file, one absence each."""
    return csv_text(
        ["carer_reference", "carer_name", "kind", "ends_on", "interviewed_on", "days"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.ends_on.isoformat(),
                "" if row.interviewed_on is None else row.interviewed_on.isoformat(),
                "" if row.days is None else str(row.days),
            ]
            for row in report.rows
        ],
    )
