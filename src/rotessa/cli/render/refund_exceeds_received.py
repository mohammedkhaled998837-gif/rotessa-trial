"""Refunds beyond what was received, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_exceeds_received import RefundExceedsReceived


def refund_exceeds_received_text(report: RefundExceedsReceived) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "No invoice gave back more than it took in.",
        ["Invoice", "Funder", "Received", "Refunded", "Over", "Last refund"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            money(row.received_cents),
            money(row.refunded_cents),
            money(row.over_cents),
            row.last_refund_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices gave back more than they took in, "
        f"{money(report.over_cents)} of money the agency never received"
    )


def refund_exceeds_received_csv(report: RefundExceedsReceived) -> str:
    """The same rows as a file."""
    return csv_text(
        ["invoice_reference", "funder_reference", "received", "refunded", "over", "last_refund_on"],
        [
            [
                row.invoice_reference,
                row.funder_reference,
                f"{row.received_cents / 100:.2f}",
                f"{row.refunded_cents / 100:.2f}",
                f"{row.over_cents / 100:.2f}",
                row.last_refund_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
