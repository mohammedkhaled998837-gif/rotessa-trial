"""Complaints about clients who have left, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_after_client_left import ComplaintAfterClientLeftReport


def complaint_after_client_left_table(report: ComplaintAfterClientLeftReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "reference",
            "client_reference",
            "client_status",
            "received_on",
            "state",
            "outcome",
        ],
        rows=[
            (
                row.reference,
                row.client_reference,
                row.client_status,
                row.received_on.isoformat(),
                row.state,
                row.outcome,
            )
            for row in report.rows
        ],
        headings=["Complaint", "Client", "Status", "Received", "State"],
        empty="Every complaint is about a client whose care is running.",
        total=(
            f"{report.complaints} of {report.received} complaints are about clients whose "
            "care has ended"
        ),
        display_rows=[
            [
                row.reference,
                row.client_reference,
                row.client_status,
                row.received_on.isoformat(),
                row.state,
            ]
            for row in report.rows
        ],
    )
