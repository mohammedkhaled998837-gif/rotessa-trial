"""Visits whose minutes and window disagree, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.timeframe import format_clock
from rotessa.domain.visit_duration_mismatch import VisitDurationMismatchReport


def visit_duration_mismatch_text(report: VisitDurationMismatchReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every visit is worth the length of its window.",
        ["Client", "Day", "Window", "Window minutes", "Minutes"],
        lambda row: [
            row.client_reference,
            row.visit_date.isoformat(),
            f"{format_clock(row.start_minute)}-{format_clock(row.end_minute)}",
            str(row.window_minutes),
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.visits} of {report.rostered} rostered visits carry minutes their "
        f"window does not support, {report.minutes:+d} minutes against the diary"
    )


def visit_duration_mismatch_csv(report: VisitDurationMismatchReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "start", "end", "minutes", "window_minutes"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                format_clock(row.start_minute),
                format_clock(row.end_minute),
                str(row.minutes),
                str(row.window_minutes),
            ]
            for row in report.rows
        ],
    )
