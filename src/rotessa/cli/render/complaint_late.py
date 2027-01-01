"""Late complaints, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_late import ComplaintLate


def _share(value: float | None) -> str:
    """A share of the answered complaints, or a dash when nothing was answered."""
    return "-" if value is None else f"{value:.0%}"


def complaint_late_table(report: ComplaintLate) -> ReportTable:
    """Every complaint answered past the target, the worst first."""
    return ReportTable(
        fields=["reference", "received_on", "answered_on", "days_taken", "days_over"],
        rows=[
            (
                row.reference,
                row.received_on.isoformat(),
                row.answered_on.isoformat(),
                row.days_taken,
                row.days_over,
            )
            for row in report.rows
        ],
        headings=["Complaint", "Received", "Answered", "Days taken", "Over"],
        empty=f"No complaint took more than {report.target_days} days to answer.",
        total=(
            f"{report.late} of {report.answered} answered complaints came past "
            f"{report.target_days} days ({_share(report.share)}), the worst by "
            f"{report.worst_days_over} days"
        ),
        display_rows=[
            [
                row.reference,
                row.received_on.isoformat(),
                row.answered_on.isoformat(),
                str(row.days_taken),
                f"{row.days_over}d",
            ]
            for row in report.rows
        ],
    )
