"""What happened to the doses that were due, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_outcomes import MedicationOutcomes


def medication_outcomes_table(report: MedicationOutcomes) -> ReportTable:
    """Each outcome, the doses it covers and its share."""
    return ReportTable(
        fields=["outcome", "doses", "share_bp"],
        rows=[
            (
                row.outcome,
                row.doses,
                row.share_bp(total=report.doses),
            )
            for row in report.rows
        ],
        headings=["Outcome", "Doses", "Share"],
        empty="No doses were recorded in the window.",
        total=(f"{report.doses} doses recorded in the window"),
        display_rows=[
            [
                row.outcome,
                str(row.doses),
                percent(row.share_bp(total=report.doses)),
            ]
            for row in report.rows
        ],
    )
