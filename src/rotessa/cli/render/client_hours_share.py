"""How much of the rota one client carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_hours_share import ClientHoursShare


def client_hours_share_text(report: ClientHoursShare) -> str:
    """Each client's visits, delivered hours and share of the rota."""
    body = listing(
        report.clients,
        "No delivered care in the window.",
        ["Client", "Name", "Visits", "Hours", "Share"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.visits),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            f"{report.share_bp(row) / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {report.visits} visits, {report.minutes // 60}h "
        f"{report.minutes % 60:02d}m delivered"
    )


def client_hours_share_csv(report: ClientHoursShare) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "visits", "minutes", "share_bp"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                str(row.minutes),
                str(report.share_bp(row)),
            ]
            for row in report.clients
        ],
    )
