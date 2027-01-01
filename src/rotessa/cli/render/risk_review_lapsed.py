"""Client risk reviews past due, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.risk_review_lapsed import RiskReviewLapsed


def risk_review_lapsed_table(report: RiskReviewLapsed) -> ReportTable:
    """Every review past due, the longest overdue first."""
    return ReportTable(
        fields=["client_reference", "kind", "level", "review_due_on", "overdue_days"],
        rows=[
            (
                row.client_reference,
                row.kind,
                row.level,
                row.review_due_on.isoformat(),
                row.overdue_days,
            )
            for row in report.rows
        ],
        headings=["Client", "Risk", "Level", "Was due", "Overdue"],
        empty="No client risk review is past its date as of that day.",
        total=(
            f"{report.reviews} reviews are past their date for {report.clients} clients "
            f"as of {report.as_of.isoformat()}, {report.high} of them high"
        ),
        display_rows=[
            [
                row.client_reference,
                row.kind,
                row.level,
                row.review_due_on.isoformat(),
                f"{row.overdue_days}d",
            ]
            for row in report.rows
        ],
    )
