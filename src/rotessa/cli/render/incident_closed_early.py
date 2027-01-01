"""Incidents closed before they happened, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_closed_early import IncidentClosedEarlyReport


def incident_closed_early_table(report: IncidentClosedEarlyReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "incident_id",
            "client_reference",
            "occurred_on",
            "closed_on",
            "days_backwards",
            "severity",
        ],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.closed_on.isoformat(),
                row.days_backwards,
                row.severity,
            )
            for row in report.rows
        ],
        headings=["Incident", "Client", "Happened", "Closed", "Days backwards", "Level"],
        empty="Every incident is closed after it happened.",
        total=(
            f"{report.incidents} of {report.recorded} incidents were closed before they "
            f"happened, {report.high} of them high"
        ),
    )
