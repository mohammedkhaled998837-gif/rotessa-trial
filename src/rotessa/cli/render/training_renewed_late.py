"""Late renewals, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_renewed_late import TrainingRenewedLate


def training_renewed_late_text(report: TrainingRenewedLate) -> str:
    """The earliest renewal first."""
    body = listing(
        report.rows,
        "Every certificate was renewed before the one before it ran out.",
        ["Carer", "Course", "Expired", "Renewed", "Gap"],
        lambda row: [
            row.carer_reference,
            row.course,
            row.expired_on.isoformat(),
            row.renewed_on.isoformat(),
            f"{row.gap_days} days",
        ],
    )
    return (
        f"{body}\n  {report.late} of {report.renewals} renewals came after the old certificate had "
        f"expired, {report.gap_days} days of cover missing across {report.carers} carers"
    )


def training_renewed_late_csv(report: TrainingRenewedLate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "course", "expired_on", "renewed_on", "gap_days"],
        [
            [
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                row.renewed_on.isoformat(),
                str(row.gap_days),
            ]
            for row in report.rows
        ],
    )
