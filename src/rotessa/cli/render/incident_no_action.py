"""Incidents with nothing promised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_no_action import IncidentNoAction


def incident_no_action_table(report: IncidentNoAction) -> ReportTable:
    """Every incident with nothing promised, the earliest first."""
    return ReportTable(
        fields=["incident_id", "client_reference", "occurred_on", "category", "severity"],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
            )
            for row in report.rows
        ],
        headings=["Incident", "Client", "Happened", "Kind", "Level"],
        empty="Every incident carries an action.",
        total=(f"{report.incidents} incidents carry no action, {report.high} of them high"),
    )
