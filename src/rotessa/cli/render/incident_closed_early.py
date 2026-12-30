"""Incidents closed before they happened, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_closed_early import IncidentClosedEarlyReport


def incident_closed_early_text(report: IncidentClosedEarlyReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every incident is closed after it happened.",
        ["Incident", "Client", "Happened", "Closed", "Days backwards", "Level"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.occurred_on.isoformat(),
            row.closed_on.isoformat(),
            str(row.days_backwards),
            row.severity,
        ],
    )
    return (
        f"{body}\n  {report.incidents} of {report.recorded} incidents were closed before they "
        f"happened, {report.high} of them high"
    )


def incident_closed_early_csv(report: IncidentClosedEarlyReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "incident_id",
            "client_reference",
            "occurred_on",
            "closed_on",
            "days_backwards",
            "severity",
        ],
        [
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.closed_on.isoformat(),
                str(row.days_backwards),
                row.severity,
            ]
            for row in report.rows
        ],
    )
