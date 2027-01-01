"""Incidents for clients who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_after_client_left import IncidentAfterClientLeftReport


def incident_after_client_left_table(report: IncidentAfterClientLeftReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "incident_id",
            "client_reference",
            "client_status",
            "occurred_on",
            "category",
            "severity",
            "state",
        ],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.client_status,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                row.state,
            )
            for row in report.rows
        ],
        headings=["Incident", "Client", "Status", "Happened", "Kind", "Level", "State"],
        empty="Every incident belongs to a client whose care is running.",
        total=(
            f"{report.incidents} of {report.recorded} incidents belong to {report.clients} "
            "clients whose care has ended"
        ),
    )
