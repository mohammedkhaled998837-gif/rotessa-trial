"""Which clients incidents happen to, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_clients import IncidentClientReport


def incident_clients_table(report: IncidentClientReport) -> ReportTable:
    """Each client's incidents, the serious ones beside them."""
    return ReportTable(
        fields=["client", "name", "incidents", "serious", "last_on"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.incidents,
                row.serious,
                row.last_on.isoformat(),
            )
            for row in report.clients
        ],
        headings=["Client", "Name", "Incidents", "Serious", "Last"],
        empty="No incident in the window.",
        total=(f"{report.incidents} incidents, {report.serious} of them serious"),
    )
