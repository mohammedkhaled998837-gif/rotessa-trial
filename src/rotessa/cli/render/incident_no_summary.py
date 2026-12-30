"""Incidents with no summary, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_no_summary import IncidentNoSummary


def incident_no_summary_text(report: IncidentNoSummary) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every incident says what happened.",
        ["Incident", "Client", "Happened", "Kind", "Level", "State"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.occurred_on.isoformat(),
            row.category,
            row.severity,
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.incidents} of {report.recorded} incidents say nothing about what "
        f"happened, {report.high} of them high"
    )


def incident_no_summary_csv(report: IncidentNoSummary) -> str:
    """The same rows as a file."""
    return csv_text(
        ["incident_id", "client_reference", "occurred_on", "category", "severity", "state"],
        [
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                row.state,
            ]
            for row in report.rows
        ],
    )
