"""Complaints with no client attached, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_no_client import ComplaintNoClient


def complaint_no_client_table(report: ComplaintNoClient) -> ReportTable:
    """The oldest first."""
    return ReportTable(
        fields=["reference", "received_on", "raised_by", "state"],
        rows=[
            (
                row.reference,
                row.received_on.isoformat(),
                row.raised_by,
                row.state,
            )
            for row in report.rows
        ],
        headings=["Complaint", "Received", "Raised by", "State"],
        empty="Every complaint names the client it is about.",
        total=(f"{report.complaints} complaints are attached to no client"),
    )
