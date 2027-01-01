"""Medicines that stop before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_ends_early import MedicationEndsEarly


def medication_ends_early_table(report: MedicationEndsEarly) -> ReportTable:
    """By client."""
    return ReportTable(
        fields=[
            "medication_id",
            "client_reference",
            "name",
            "starts_on",
            "ends_on",
            "days_backwards",
        ],
        rows=[
            (
                row.medication_id,
                row.client_reference,
                row.name,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.days_backwards,
            )
            for row in report.rows
        ],
        headings=["Client", "Medicine", "From", "To", "Days backwards", "Status"],
        empty="Every medicine runs from its start to its end.",
        total=(f"{report.medicines} medicines for {report.clients} clients stop before they start"),
        display_rows=[
            [
                row.client_reference,
                row.name,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_backwards),
                row.status,
            ]
            for row in report.rows
        ],
    )
