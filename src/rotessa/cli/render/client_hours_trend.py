"""How much care each client had, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_hours_trend import ClientHoursTrend


def client_hours_trend_text(report: ClientHoursTrend) -> str:
    """Each client's months, the client's own months read together."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Client", "Month", "Hours"],
        lambda row: [
            row.client_reference,
            row.month_start.isoformat()[:7],
            signed_hours(row.delivered_minutes),
        ],
    )
    return (
        f"{body}\n  {signed_hours(report.delivered_minutes)} delivered"
        f" across {report.clients} clients"
    )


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
