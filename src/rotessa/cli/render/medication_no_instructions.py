"""Medicines with no instructions, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_no_instructions import MedicationNoInstructions


def medication_no_instructions_table(report: MedicationNoInstructions) -> ReportTable:
    """By client, then by time of day."""
    return ReportTable(
        fields=["client_reference", "client_name", "name", "dose", "due_minute", "starts_on"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.name,
                row.dose,
                row.due_minute,
                row.starts_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Medicine", "Dose", "Due"],
        empty="Every medicine says how it is given.",
        total=(
            f"{report.medicines} active medicines on {report.clients} clients carry no instructions"
        ),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                row.name,
                row.dose,
                f"{row.due_minute // 60:02d}:{row.due_minute % 60:02d}",
            ]
            for row in report.rows
        ],
    )
