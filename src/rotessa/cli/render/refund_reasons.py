"""What went back to funders by reason, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_reasons import RefundReasons


def refund_reasons_text(report: RefundReasons) -> str:
    """Each month's reasons, biggest first."""
    body = listing(
        report.rows,
        "Nothing was sent back to a funder in the window.",
        ["Month", "Reason", "Refunds", "Sent back", "Share of month"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.reason,
            str(row.refunds),
            money(row.amount_cents),
            f"{row.share:.0%}",
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} sent back across {report.reasons} reasons"


def refund_reasons_csv(report: RefundReasons) -> str:
    """The same rows as a file."""
    return csv_text(
        ["month", "reason", "refunds", "amount_cents", "month_total_cents", "share"],
        [
            [
                row.month_start.isoformat()[:7],
                row.reason,
                str(row.refunds),
                str(row.amount_cents),
                str(row.month_total_cents),
                f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
