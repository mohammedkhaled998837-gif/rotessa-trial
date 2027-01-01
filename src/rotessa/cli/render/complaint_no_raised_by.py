"""Complaints with nobody attached, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_no_raised_by import ComplaintNoRaisedBy


def complaint_no_raised_by_table(report: ComplaintNoRaisedBy) -> ReportTable:
    """The earliest received first."""
    return ReportTable(
        fields=["reference", "client_reference", "received_on", "state", "summary"],
        rows=[
            (
                row.reference,
                row.client_reference,
                row.received_on.isoformat(),
                row.state,
                row.summary,
            )
            for row in report.rows
        ],
        headings=["Complaint", "Client", "Received", "State"],
        empty="Every complaint says who raised it.",
        total=(
            f"{report.complaints} of {report.received} complaints received do not say who "
            "raised them"
        ),
        display_rows=[
            [
                row.reference,
                row.client_reference,
                row.received_on.isoformat(),
                row.state,
            ]
            for row in report.rows
        ],
    )
