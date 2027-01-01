"""Complaints whose dates run backwards, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_out_of_order import ComplaintOutOfOrderReport


def complaint_out_of_order_table(report: ComplaintOutOfOrderReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "reference",
            "received_on",
            "acknowledged_on",
            "responded_on",
            "closed_on",
            "problem",
        ],
        rows=[
            (
                row.reference,
                row.received_on.isoformat(),
                "" if row.acknowledged_on is None else row.acknowledged_on.isoformat(),
                "" if row.responded_on is None else row.responded_on.isoformat(),
                "" if row.closed_on is None else row.closed_on.isoformat(),
                row.what_is_wrong,
            )
            for row in report.rows
        ],
        headings=["Complaint", "Received", "Acknowledged", "Answered", "Closed", "What is wrong"],
        empty="Every complaint's dates run forwards.",
        total=(
            f"{report.complaints} of {report.received} complaints have dates that run backwards"
        ),
    )
