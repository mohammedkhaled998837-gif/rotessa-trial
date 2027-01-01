"""Invoices held in open queries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.dispute_open import DisputeOpen


def dispute_open_table(report: DisputeOpen) -> ReportTable:
    """Every open query, the oldest first."""
    return ReportTable(
        fields=["invoice_number", "reason", "amount_cents", "opened_on", "open_days"],
        rows=[
            (
                row.invoice_number,
                row.reason,
                row.amount_cents,
                row.opened_on.isoformat(),
                row.open_days,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Reason", "Held", "Opened", "Open"],
        empty="No invoice is held in a query as of that day.",
        total=(
            f"{money(report.held_cents)} held across {report.queries} invoices as of "
            f"{report.as_of.isoformat()}, the oldest {report.oldest_days} days"
        ),
        display_rows=[
            [
                row.invoice_number,
                row.reason,
                money(row.amount_cents),
                row.opened_on.isoformat(),
                f"{row.open_days}d",
            ]
            for row in report.rows
        ],
    )
