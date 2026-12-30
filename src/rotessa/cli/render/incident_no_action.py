"""Incidents with nothing promised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_no_action import IncidentNoAction


def incident_no_action_text(report: IncidentNoAction) -> str:
    """Every incident with nothing promised, the earliest first."""
    body = listing(
        report.rows,
        "Every incident carries an action.",
        ["Incident", "Client", "Happened", "Kind", "Level"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.occurred_on.isoformat(),
            row.category,
            row.severity,
        ],
    )
    return f"{body}\n  {report.incidents} incidents carry no action, {report.high} of them high"


def incident_no_action_csv(report: IncidentNoAction) -> str:
    """The same rows as a file."""
    return csv_text(
        ["incident_id", "client_reference", "occurred_on", "category", "severity"],
        [
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
            ]
            for row in report.rows
        ],
    )
