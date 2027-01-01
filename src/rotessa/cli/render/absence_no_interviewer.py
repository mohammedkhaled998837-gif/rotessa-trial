"""Interviews with nobody named, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.absence_no_interviewer import AbsenceNoInterviewer


def absence_no_interviewer_table(report: AbsenceNoInterviewer) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["carer_reference", "kind", "starts_on", "ended_on"],
        rows=[
            (
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                row.ended_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "Kind", "From", "To"],
        empty="Every return to work conversation names who held it.",
        total=(
            f"{report.absences} of {report.interviewed} interviewed absences name nobody "
            "who held the conversation"
        ),
    )
