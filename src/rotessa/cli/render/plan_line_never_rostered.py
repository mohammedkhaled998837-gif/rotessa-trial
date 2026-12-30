"""Agreed care that never reached the rota, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_line_never_rostered import PlanLineNeverRosteredReport
from rotessa.domain.timeframe import format_clock


def plan_line_never_rostered_text(report: PlanLineNeverRosteredReport) -> str:
    """By client."""
    body = listing(
        report.rows,
        "Every agreed visit reached the rota.",
        ["Client", "Plan", "Day", "Starts", "Minutes", "Task", "Weeks"],
        lambda row: [
            row.client_reference,
            f"v{row.plan_version}",
            row.weekday,
            format_clock(row.start_minute),
            str(row.minutes),
            row.task,
            str(row.weeks),
        ],
    )
    return (
        f"{body}\n  {report.lines} agreed plan lines put nothing on the rota, "
        f"{report.minutes} minutes of agreed care nobody was sent to deliver"
    )


def plan_line_never_rostered_csv(report: PlanLineNeverRosteredReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "plan_version", "weekday", "start", "minutes", "task", "weeks"],
        [
            [
                row.client_reference,
                str(row.plan_version),
                row.weekday,
                format_clock(row.start_minute),
                str(row.minutes),
                row.task,
                str(row.weeks),
            ]
            for row in report.rows
        ],
    )
