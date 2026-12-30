"""What each client was billed month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_billing_trend import ClientBillingTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def client_billing_trend_text(report: ClientBillingTrend) -> str:
    """Each client's months, the client's own months read together."""
    body = listing(
        report.rows,
        "Nothing was billed in the window.",
        ["Client", "Month", "Hours", "Billed"],
        lambda row: [
            row.client_reference,
            row.month_start.isoformat()[:7],
            _hours(row.minutes),
            money(row.billed_cents),
        ],
    )
    return (
        f"{body}\n  {money(report.billed_cents)} billed across {report.clients} clients "
        f"and {len({row.month_start for row in report.rows})} months"
    )


def client_billing_trend_csv(report: ClientBillingTrend) -> str:
    """The same rows as a file, one client and month each."""
    return csv_text(
        ["client_reference", "month", "minutes", "billed_cents"],
        [
            [
                row.client_reference,
                row.month_start.isoformat()[:7],
                str(row.minutes),
                str(row.billed_cents),
            ]
            for row in report.rows
        ],
    )
