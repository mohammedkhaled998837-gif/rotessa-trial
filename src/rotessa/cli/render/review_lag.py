"""How late care plan reviews happen, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.review_lag import ReviewLagReport


def review_lag_table(report: ReviewLagReport) -> ReportTable:
    """Each review that happened, the day it was due and the days it was late."""
    return ReportTable(
        fields=["client", "name", "review_due", "reviewed_on", "days_late"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.review_due_on.isoformat(),
                row.reviewed_on.isoformat(),
                row.days_late,
            )
            for row in report.reviews
        ],
        headings=["Client", "Name", "Due", "Rewritten", "Days late"],
        empty="No care plan was rewritten in the window.",
        total=(
            f"{len(report.reviews)} reviews, {report.late} of them late, "
            f"{report.average_days} days on average"
        ),
    )
