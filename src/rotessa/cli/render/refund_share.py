"""How much of the money that came in went back out, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_share import RefundShare


def refund_share_text(report: RefundShare) -> str:
    """Each month's refunds, the money that arrived and the share."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Refunds", "Refunded", "Received", "Share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.refunds),
            money(month.refunded_cents),
            money(month.received_cents),
            "-" if month.share_bp is None else f"{month.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.refunded_cents)} refunded against "
        f"{money(report.received_cents)} received"
    )


def refund_share_csv(report: RefundShare) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "refunds", "refunded_cents", "received_cents", "share_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.refunds),
                str(month.refunded_cents),
                str(month.received_cents),
                "" if month.share_bp is None else str(month.share_bp),
            ]
            for month in report.months
        ],
    )
