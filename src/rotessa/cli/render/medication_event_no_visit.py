"""Doses with no visit, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_event_no_visit import MedicationEventNoVisit


def medication_event_no_visit_table(report: MedicationEventNoVisit) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["event_id", "client_reference", "medicine", "due_on", "outcome", "recorded_by"],
        rows=[
            (
                row.event_id,
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.outcome,
                row.recorded_by,
            )
            for row in report.rows
        ],
        headings=["Client", "Medicine", "Due", "Outcome", "Recorded by"],
        empty="Every dose is recorded against the visit it was given in.",
        total=(
            f"{report.doses} doses for {report.clients} clients carry no visit, "
            f"{report.given} of them recorded as given"
        ),
        display_rows=[
            [
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.outcome,
                row.recorded_by,
            ]
            for row in report.rows
        ],
    )
