"""Incidents closed with no closing day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_closed_no_date import IncidentClosedNoDate


def incident_closed_no_date_table(report: IncidentClosedNoDate) -> ReportTable:
    """By the day the incident happened."""
    return ReportTable(
        fields=["incident_id", "client_reference", "occurred_on", "severity"],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.severity,
            )
            for row in report.rows
        ],
        headings=["Occurred", "Client", "Severity"],
        empty="Every closed incident records the day it closed.",
        total=(f"{report.incidents} closed incidents record no closing day"),
        display_rows=[
            [row.occurred_on.isoformat(), row.client_reference, row.severity] for row in report.rows
        ],
    )
