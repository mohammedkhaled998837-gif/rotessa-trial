"""Open incidents, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.incident_open import IncidentOpen


def incident_open_table(report: IncidentOpen) -> ReportTable:
    """Every open incident, the oldest first."""
    return ReportTable(
        fields=[
            "incident_id",
            "client_reference",
            "occurred_on",
            "category",
            "severity",
            "open_days",
        ],
        rows=[
            (
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                row.open_days,
            )
            for row in report.rows
        ],
        headings=["Incident", "Client", "Happened", "Kind", "Level", "Open"],
        empty="No incident is open as of that day.",
        total=(
            f"{report.incidents} incidents are open for {report.clients} clients as of "
            f"{report.as_of.isoformat()}, {report.high} of them high, the oldest "
            f"{report.oldest_days} days"
        ),
        display_rows=[
            [
                row.incident_id,
                row.client_reference,
                row.occurred_on.isoformat(),
                row.category,
                row.severity,
                f"{row.open_days}d",
            ]
            for row in report.rows
        ],
    )
