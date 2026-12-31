"""How much of the billing was given up on, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_share import WriteOffShare


def write_off_share_text(report: WriteOffShare) -> str:
    """Each month's write-offs, the billing behind them and the share."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Write-offs", "Written off", "Billed with tax", "Share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.write_offs),
            money(month.written_off_cents),
            money(month.billed_cents),
            "-" if month.share_bp is None else f"{month.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.written_off_cents)} written off against "
        f"{money(report.billed_cents)} billed with tax"
    )


def write_off_share_csv(report: WriteOffShare) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "write_offs", "written_off_cents", "billed_cents", "share_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.write_offs),
                str(month.written_off_cents),
                str(month.billed_cents),
                "" if month.share_bp is None else str(month.share_bp),
            ]
            for month in report.months
        ],
    )
