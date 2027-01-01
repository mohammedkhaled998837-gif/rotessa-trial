"""What is held in open queries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.dispute_exposure import DisputeExposure


def dispute_exposure_table(report: DisputeExposure) -> ReportTable:
    """Each contract's open queries, what they hold and how old the oldest is."""
    return ReportTable(
        fields=["funder_reference", "disputes", "amount_cents", "oldest_days"],
        rows=[
            (
                row.funder_reference,
                row.disputes,
                row.amount_cents,
                row.oldest_days,
            )
            for row in report.rows
        ],
        headings=["Contract", "Queries", "Held", "Oldest"],
        empty="No query is open against any contract.",
        total=(
            f"{money(report.amount_cents)} held across {report.disputes} queries "
            "the funders have not settled"
        ),
        display_rows=[
            [
                row.funder_reference,
                str(row.disputes),
                money(row.amount_cents),
                f"{row.oldest_days} days",
            ]
            for row in report.rows
        ],
    )
