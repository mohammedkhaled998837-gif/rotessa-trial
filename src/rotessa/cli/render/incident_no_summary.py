"""Incidents with no summary, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_no_summary import IncidentNoSummary


def incident_no_summary_table(report: IncidentNoSummary) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["incident_id", "client_reference", "occurred_on", "category", "severity", "state"],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                row.state,
            )
            for row in report.rows
        ],
        headings=["Incident", "Client", "Happened", "Kind", "Level", "State"],
        empty="Every incident says what happened.",
        total=(
            f"{report.incidents} of {report.recorded} incidents say nothing about what "
            f"happened, {report.high} of them high"
        ),
    )
