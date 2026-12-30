"""Incidents closed with no closing day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_closed_no_date import IncidentClosedNoDate


def incident_closed_no_date_text(report: IncidentClosedNoDate) -> str:
    """By the day the incident happened."""
    body = listing(
        report.rows,
        "Every closed incident records the day it closed.",
        ["Occurred", "Client", "Severity"],
        lambda row: [row.occurred_on.isoformat(), row.client_reference, row.severity],
    )
    return f"{body}\n  {report.incidents} closed incidents record no closing day"


def incident_closed_no_date_csv(report: IncidentClosedNoDate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["incident_id", "client_reference", "occurred_on", "severity"],
        [
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.severity,
            ]
            for row in report.rows
        ],
    )
