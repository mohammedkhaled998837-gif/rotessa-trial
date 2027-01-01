"""What each client was billed month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_billing_trend import ClientBillingTrend


def client_billing_trend_table(report: ClientBillingTrend) -> ReportTable:
    """Each client's months, the client's own months read together."""
    return ReportTable(
        fields=["client_reference", "month", "minutes", "billed_cents"],
        rows=[
            (
                row.client_reference,
                row.month_start.isoformat()[:7],
                row.minutes,
                row.billed_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Month", "Hours", "Billed"],
        empty="Nothing was billed in the window.",
        total=(
            f"{money(report.billed_cents)} billed across {report.clients} clients "
            f"and {len({row.month_start for row in report.rows})} months"
        ),
        display_rows=[
            [
                row.client_reference,
                row.month_start.isoformat()[:7],
                signed_hours(row.minutes),
                money(row.billed_cents),
            ]
            for row in report.rows
        ],
    )
