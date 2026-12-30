"""Visits with no plan line behind them, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_no_plan import VisitNoPlan


def visit_no_plan_text(report: VisitNoPlan) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every visit has a plan line behind it.",
        ["Visit", "Client", "Date", "Window", "Minutes", "State"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.visit_date.isoformat(),
            row.window,
            str(row.minutes),
            row.state,
        ],
    )
    return f"{body}\n  {report.visits} visits have no plan line, {report.minutes} minutes"


def visit_no_plan_csv(report: VisitNoPlan) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "window", "minutes", "state"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.window,
                str(row.minutes),
                row.state,
            ]
            for row in report.rows
        ],
    )
