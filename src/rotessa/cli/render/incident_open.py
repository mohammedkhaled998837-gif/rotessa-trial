"""Open incidents, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_open import IncidentOpen


def incident_open_text(report: IncidentOpen) -> str:
    """Every open incident, the oldest first."""
    body = listing(
        report.rows,
        "No incident is open as of that day.",
        ["Incident", "Client", "Happened", "Kind", "Level", "Open"],
        lambda row: [
            row.incident_id,
            row.client_reference,
            row.occurred_on.isoformat(),
            row.category,
            row.severity,
            f"{row.open_days}d",
        ],
    )
    return (
        f"{body}\n  {report.incidents} incidents are open for {report.clients} clients as of "
        f"{report.as_of.isoformat()}, {report.high} of them high, the oldest "
        f"{report.oldest_days} days"
    )


def incident_open_csv(report: IncidentOpen) -> str:
    """The same rows as a file."""
    return csv_text(
        ["incident_id", "client_reference", "occurred_on", "category", "severity", "open_days"],
        [
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                str(row.open_days),
            ]
            for row in report.rows
        ],
    )
