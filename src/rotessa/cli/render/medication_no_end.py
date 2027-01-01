"""Medicines with no end date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_no_end import MedicationNoEnd


def medication_no_end_table(report: MedicationNoEnd) -> ReportTable:
    """By client."""
    return ReportTable(
        fields=["client_reference", "client_name", "name", "dose", "starts_on"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.name,
                row.dose,
                row.starts_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Medicine", "Dose", "Started"],
        empty="Every medicine has an end date.",
        total=(f"{report.medicines} active medicines on {report.clients} clients have no end date"),
    )
