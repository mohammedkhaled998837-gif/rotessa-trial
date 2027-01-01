"""Visits on lapsed clearances, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credentials import label
from rotessa.domain.visit_with_lapsed_clearance import VisitWithLapsedClearanceReport


def visit_with_lapsed_clearance_table(report: VisitWithLapsedClearanceReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "visit_id",
            "carer_reference",
            "client_reference",
            "visit_date",
            "kind",
            "expired_on",
            "days_lapsed",
        ],
        rows=[
            (
                row.visit_id,
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.kind,
                row.expired_on.isoformat(),
                row.days_lapsed,
            )
            for row in report.rows
        ],
        headings=["Carer", "Client", "Day", "Clearance", "Expired", "Days"],
        empty="Every delivered visit ran on a clearance that was still in date.",
        total=(
            f"{report.lapses} delivered visits ran on a clearance that had expired, across "
            f"{report.carers} carers, out of {report.visits} visits in the window"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                label(row.kind),
                row.expired_on.isoformat(),
                str(row.days_lapsed),
            ]
            for row in report.rows
        ],
    )
