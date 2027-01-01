"""Absences that end before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.absence_ends_early import AbsenceEndsEarly


def absence_ends_early_table(report: AbsenceEndsEarly) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["absence_id", "carer_reference", "kind", "starts_on", "ends_on", "days_backwards"],
        rows=[
            (
                row.absence_id,
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.days_backwards,
            )
            for row in report.rows
        ],
        headings=["Carer", "Kind", "From", "To", "Days backwards"],
        empty="Every absence ends after it starts.",
        total=(f"{report.absences} of {report.recorded} absences end before they start"),
        display_rows=[
            [
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_backwards),
            ]
            for row in report.rows
        ],
    )
