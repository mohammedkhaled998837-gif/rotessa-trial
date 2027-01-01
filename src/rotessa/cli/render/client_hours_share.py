"""How much of the rota one client carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_hours_share import ClientHoursShare


def client_hours_share_table(report: ClientHoursShare) -> ReportTable:
    """Each client's visits, delivered hours and share of the rota."""
    return ReportTable(
        fields=["client", "name", "visits", "minutes", "share_bp"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.visits,
                row.minutes,
                report.share_bp(row),
            )
            for row in report.clients
        ],
        headings=["Client", "Name", "Visits", "Hours", "Share"],
        empty="No delivered care in the window.",
        total=(
            f"{report.visits} visits, {report.minutes // 60}h {report.minutes % 60:02d}m delivered"
        ),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                signed_hours(row.minutes),
                f"{report.share_bp(row) / 100:.1f}%",
            ]
            for row in report.clients
        ],
    )
