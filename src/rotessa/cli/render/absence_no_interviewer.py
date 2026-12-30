"""Interviews with nobody named, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_no_interviewer import AbsenceNoInterviewer


def absence_no_interviewer_text(report: AbsenceNoInterviewer) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every return to work conversation names who held it.",
        ["Carer", "Kind", "From", "To"],
        lambda row: [
            row.carer_reference,
            row.kind,
            row.starts_on.isoformat(),
            row.ended_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.absences} of {report.interviewed} interviewed absences name nobody "
        "who held the conversation"
    )


def absence_no_interviewer_csv(report: AbsenceNoInterviewer) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "starts_on", "ended_on"],
        [
            [
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                row.ended_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
