"""Visits with no plan line behind them, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_no_plan import VisitNoPlan


def visit_no_plan_table(report: VisitNoPlan) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["visit_id", "client_reference", "visit_date", "window", "minutes", "state"],
        rows=[
            (
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.window,
                row.minutes,
                row.state,
            )
            for row in report.rows
        ],
        headings=["Visit", "Client", "Date", "Window", "Minutes", "State"],
        empty="Every visit has a plan line behind it.",
        total=(f"{report.visits} visits have no plan line, {report.minutes} minutes"),
    )
