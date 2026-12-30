"""How much care each client had, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_hours_trend import ClientHoursTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def client_hours_trend_text(report: ClientHoursTrend) -> str:
    """Each client's months, the client's own months read together."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Client", "Month", "Hours"],
        lambda row: [
            row.client_reference,
            row.month_start.isoformat()[:7],
            _hours(row.delivered_minutes),
        ],
    )
    return f"{body}\n  {_hours(report.delivered_minutes)} delivered across {report.clients} clients"


def client_hours_trend_csv(report: ClientHoursTrend) -> str:
    """The same rows as a file, one client and month each."""
    return csv_text(
        ["client_reference", "month", "delivered_minutes"],
        [
            [
                row.client_reference,
                row.month_start.isoformat()[:7],
                str(row.delivered_minutes),
            ]
            for row in report.rows
        ],
    )
