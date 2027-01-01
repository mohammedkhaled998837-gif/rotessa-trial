"""Visits booked on a carer's never-work day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_on_carer_pattern import VisitOnCarerPattern


def visit_on_carer_pattern_table(report: VisitOnCarerPattern) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["visit_id", "carer_reference", "client_reference", "visit_date", "weekday", "note"],
        rows=[
            (
                row.visit_id,
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.weekday,
                row.note,
            )
            for row in report.rows
        ],
        headings=["Carer", "Client", "Day", "Weekday", "Why not"],
        empty="No visit is booked on a day its carer never works.",
        total=(
            f"{report.visits} visits are booked on days their carer never works, across "
            f"{report.carers} carers"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.weekday,
                row.note,
            ]
            for row in report.rows
        ],
    )
