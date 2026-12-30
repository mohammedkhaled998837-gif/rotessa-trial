"""Visits moved away from their plan line, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.timeframe import format_clock
from rotessa.domain.visit_moved_from_plan import VisitMovedFromPlanReport


def visit_moved_from_plan_text(report: VisitMovedFromPlanReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every visit still happens when its plan line says.",
        ["Client", "Day", "Planned", "Rostered", "Minutes"],
        lambda row: [
            row.client_reference,
            row.visit_date.isoformat(),
            f"{format_clock(row.planned_start)}-{format_clock(row.planned_end)}",
            f"{format_clock(row.start_minute)}-{format_clock(row.end_minute)}",
            f"{row.planned_minutes} to {row.minutes}",
        ],
    )
    return (
        f"{body}\n  {report.visits} visits for {report.clients} clients no longer match their "
        f"plan line, {report.minutes_moved:+d} minutes against the plan"
    )


def visit_moved_from_plan_csv(report: VisitMovedFromPlanReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "client_reference",
            "visit_date",
            "start",
            "end",
            "minutes",
            "planned_start",
            "planned_end",
            "planned_minutes",
        ],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                format_clock(row.start_minute),
                format_clock(row.end_minute),
                str(row.minutes),
                format_clock(row.planned_start),
                format_clock(row.planned_end),
                str(row.planned_minutes),
            ]
            for row in report.rows
        ],
    )
