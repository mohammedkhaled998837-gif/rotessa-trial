"""What was written off by reason, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_reasons import WriteOffReasons


def write_off_reasons_text(report: WriteOffReasons) -> str:
    """Each month's reasons, biggest first."""
    body = listing(
        report.rows,
        "Nothing was written off in the window.",
        ["Month", "Reason", "Write-offs", "Given up", "Share of month"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.reason,
            str(row.write_offs),
            money(row.amount_cents),
            f"{row.share:.0%}",
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} given up across {report.reasons} reasons"


def write_off_reasons_csv(report: WriteOffReasons) -> str:
    """The same rows as a file."""
    return csv_text(
        ["month", "reason", "write_offs", "amount_cents", "month_total_cents", "share"],
        [
            [
                row.month_start.isoformat()[:7],
                row.reason,
                str(row.write_offs),
                str(row.amount_cents),
                str(row.month_total_cents),
                f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
