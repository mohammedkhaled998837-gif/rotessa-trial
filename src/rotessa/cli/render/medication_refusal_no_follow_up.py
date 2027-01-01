"""Refusals nobody followed up, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_refusal_no_follow_up import MedicationRefusalNoFollowUp


def medication_refusal_no_follow_up_table(report: MedicationRefusalNoFollowUp) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["event_id", "client_reference", "medicine", "due_on", "note"],
        rows=[
            (
                row.event_id,
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.note,
            )
            for row in report.rows
        ],
        headings=["Client", "Medicine", "Due", "Note"],
        empty="Every refused dose was given again or written up.",
        total=(
            f"{report.unfollowed} refused doses for {report.clients} clients were never "
            "recorded as given again"
        ),
        display_rows=[
            [
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.note,
            ]
            for row in report.rows
        ],
    )
