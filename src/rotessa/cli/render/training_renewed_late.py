"""Late renewals, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_renewed_late import TrainingRenewedLate


def training_renewed_late_table(report: TrainingRenewedLate) -> ReportTable:
    """The earliest renewal first."""
    return ReportTable(
        fields=["carer_reference", "course", "expired_on", "renewed_on", "gap_days"],
        rows=[
            (
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                row.renewed_on.isoformat(),
                row.gap_days,
            )
            for row in report.rows
        ],
        headings=["Carer", "Course", "Expired", "Renewed", "Gap"],
        empty="Every certificate was renewed before the one before it ran out.",
        total=(
            f"{report.late} of {report.renewals} renewals came after the old certificate had "
            f"expired, {report.gap_days} days of cover missing across {report.carers} carers"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                row.renewed_on.isoformat(),
                f"{row.gap_days} days",
            ]
            for row in report.rows
        ],
    )
