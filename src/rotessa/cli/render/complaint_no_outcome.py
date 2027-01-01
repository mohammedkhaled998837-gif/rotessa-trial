"""Closed complaints with no outcome, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_no_outcome import ComplaintNoOutcome


def complaint_no_outcome_table(report: ComplaintNoOutcome) -> ReportTable:
    """The earliest received first."""
    return ReportTable(
        fields=["reference", "client_reference", "received_on", "closed_on"],
        rows=[
            (
                row.reference,
                row.client_reference,
                row.received_on.isoformat(),
                row.closed_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Complaint", "Client", "Received", "Closed"],
        empty="Every closed complaint says how it ended.",
        total=(
            f"{report.complaints} of {report.closed} closed complaints "
            f"say nothing about how they ended ({report.share}%)"
        ),
    )
