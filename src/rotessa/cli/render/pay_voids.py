"""Withdrawn pay lines, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_voids import PayVoids


def pay_voids_text(report: PayVoids) -> str:
    """The months of the window and what was withdrawn in each."""
    body = listing(
        report.months,
        "No pay line was withdrawn in the window.",
        ["Month", "Lines", "Hours", "Withdrawn", "Main reason"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.lines),
            f"{month.hours:.1f}",
            money(month.amount_cents),
            "-" if not month.reasons else month.reasons[0][0],
        ],
    )
    return f"{body}\n  {report.lines} lines withdrawn, {money(report.amount_cents)} taken back"


def pay_voids_csv(report: PayVoids) -> str:
    """The same months as a file, one row per reason."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.reasons:
            rows.append([month.month_start.isoformat()[:7], "", "0", "0", "0"])
            continue
        for reason, count in month.reasons:
            rows.append(
                [
                    month.month_start.isoformat()[:7],
                    reason,
                    str(count),
                    str(month.minutes),
                    str(month.amount_cents),
                ]
            )
    return csv_text(["month", "reason", "lines", "minutes", "amount_cents"], rows)
