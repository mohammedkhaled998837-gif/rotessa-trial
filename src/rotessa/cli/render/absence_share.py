"""How much of the team's absence one carer accounts for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.absence_share import AbsenceShare


def absence_share_table(report: AbsenceShare) -> ReportTable:
    """Each carer's days lost and their share of the team's."""
    return ReportTable(
        fields=["carer", "name", "days", "share_bp"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.days,
                report.share_bp(row),
            )
            for row in report.carers
        ],
        headings=["Carer", "Name", "Days lost", "Share"],
        empty="No absence in the window.",
        total=(f"{report.days} days lost across the team"),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                str(row.days),
                f"{report.share_bp(row) / 100:.1f}%",
            ]
            for row in report.carers
        ],
    )
