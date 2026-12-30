"""Incidents for clients who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_after_client_left import IncidentAfterClientLeftReport


def incident_after_client_left_text(report: IncidentAfterClientLeftReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every incident belongs to a client whose care is running.",
        ["Incident", "Client", "Status", "Happened", "Kind", "Level", "State"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.client_status,
            row.occurred_on.isoformat(),
            row.category,
            row.severity,
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.incidents} of {report.recorded} incidents belong to {report.clients} "
        "clients whose care has ended"
    )


def incident_after_client_left_csv(report: IncidentAfterClientLeftReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "incident_id",
            "client_reference",
            "client_status",
            "occurred_on",
            "category",
            "severity",
            "state",
        ],
        [
            [
                row.incident_id,
                row.client_reference,
                row.client_status,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                row.state,
            ]
            for row in report.rows
        ],
    )
