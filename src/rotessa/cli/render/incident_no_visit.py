"""Incidents with no visit, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_no_visit import IncidentNoVisit


def incident_no_visit_text(report: IncidentNoVisit) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every incident is tied to a visit.",
        ["Incident", "Client", "Happened", "Kind", "Level"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.occurred_on.isoformat(),
            row.category,
            row.severity,
        ],
    )
    return f"{body}\n  {report.incidents} incidents carry no visit, {report.high} of them high"


def incident_no_visit_csv(report: IncidentNoVisit) -> str:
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
