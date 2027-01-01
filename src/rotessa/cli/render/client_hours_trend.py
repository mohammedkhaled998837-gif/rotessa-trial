"""How much care each client had, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_hours_trend import ClientHoursTrend


def client_hours_trend_table(report: ClientHoursTrend) -> ReportTable:
    """Each client's months, the client's own months read together."""
    return ReportTable(
        fields=["client_reference", "month", "delivered_minutes"],
        rows=[
            (
                row.client_reference,
                row.month_start.isoformat()[:7],
                row.delivered_minutes,
            )
            for row in report.rows
        ],
        headings=["Client", "Month", "Hours"],
        empty="No care was delivered in the window.",
        total=(
            f"{signed_hours(report.delivered_minutes)} delivered across {report.clients} clients"
        ),
        display_rows=[
            [
                row.client_reference,
                row.month_start.isoformat()[:7],
                signed_hours(row.delivered_minutes),
            ]
            for row in report.rows
        ],
    )
