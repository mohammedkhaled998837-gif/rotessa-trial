"""Which clients incidents happen to, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_clients import IncidentClientReport


def incident_clients_text(report: IncidentClientReport) -> str:
    """Each client's incidents, the serious ones beside them."""
    body = listing(
        report.clients,
        "No incident in the window.",
        ["Client", "Name", "Incidents", "Serious", "Last"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.incidents),
            str(row.serious),
            row.last_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.incidents} incidents, {report.serious} of them serious"


def incident_clients_csv(report: IncidentClientReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "incidents", "serious", "last_on"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.incidents),
                str(row.serious),
                row.last_on.isoformat(),
            ]
            for row in report.clients
        ],
    )
