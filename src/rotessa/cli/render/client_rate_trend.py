"""What each client was billed an hour, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_rate_trend import ClientRateTrend


def client_rate_trend_text(report: ClientRateTrend) -> str:
    """Each client's months and the hour each was billed at."""
    body = listing(
        report.rows,
        "Nothing was billed in the window.",
        ["Client", "Month", "Hours", "Billed", "An hour"],
        lambda row: [
            row.client_reference,
            row.month_start.isoformat()[:7],
            signed_hours(row.minutes),
            money(row.billed_cents),
            "-" if row.rate_cents is None else money(row.rate_cents),
        ],
    )
    return f"{body}\n  {report.clients} clients billed across the window"


def client_rate_trend_csv(report: ClientRateTrend) -> str:
    """The same rows as a file, one client and month each."""
    return csv_text(
        ["client_reference", "month", "minutes", "billed_cents", "rate_cents"],
        [
            [
                row.client_reference,
                row.month_start.isoformat()[:7],
                str(row.minutes),
                str(row.billed_cents),
                "" if row.rate_cents is None else str(row.rate_cents),
            ]
            for row in report.rows
        ],
    )
