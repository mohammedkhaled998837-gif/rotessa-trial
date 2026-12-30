"""Invoices held in open queries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_open import DisputeOpen


def dispute_open_text(report: DisputeOpen) -> str:
    """Every open query, the oldest first."""
    body = listing(
        report.rows,
        "No invoice is held in a query as of that day.",
        ["Invoice", "Reason", "Held", "Opened", "Open"],
        lambda row: [
            row.invoice_number,
            row.reason,
            money(row.amount_cents),
            row.opened_on.isoformat(),
            f"{row.open_days}d",
        ],
    )
    return (
        f"{body}\n  {money(report.held_cents)} held across {report.queries} invoices as of "
        f"{report.as_of.isoformat()}, the oldest {report.oldest_days} days"
    )


def dispute_open_csv(report: DisputeOpen) -> str:
    """The same rows as a file."""
    return csv_text(
        ["invoice_number", "reason", "amount_cents", "opened_on", "open_days"],
        [
            [
                row.invoice_number,
                row.reason,
                str(row.amount_cents),
                row.opened_on.isoformat(),
                str(row.open_days),
            ]
            for row in report.rows
        ],
    )
