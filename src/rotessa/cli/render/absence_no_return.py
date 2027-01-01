"""Absences with no return recorded, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.absence_no_return import AbsenceNoReturn


def absence_no_return_table(report: AbsenceNoReturn) -> ReportTable:
    """Every ended absence with nothing written down, the oldest first."""
    return ReportTable(
        fields=["carer_reference", "kind", "ended_on", "days_since"],
        rows=[
            (
                row.carer_reference,
                row.kind,
                row.ended_on.isoformat(),
                row.days_since,
            )
            for row in report.rows
        ],
        headings=["Carer", "Kind", "Ended", "Days since"],
        empty="Every absence in the window has a return recorded.",
        total=(
            f"{report.absences} absences ended with no return recorded for "
            f"{report.carers} carers as of {report.as_of.isoformat()}, the oldest "
            f"{report.oldest_days} days"
        ),
    )
