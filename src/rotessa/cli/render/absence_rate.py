"""Absence rates per carer, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_rate import AbsenceRateReport


def absence_rate_text(report: AbsenceRateReport) -> str:
    """Each carer's days lost against the days the rota asked of them."""
    body = listing(
        report.carers,
        "No active carers on the books.",
        ["Carer", "Name", "Rostered days", "Days lost", "Rate"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.rostered_days),
            str(row.lost_days),
            "-" if row.rate_bp is None else f"{row.rate_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {report.lost_days} days lost across the team"


def absence_rate_csv(report: AbsenceRateReport) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "rostered_days", "lost_days", "rate_bp"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.rostered_days),
                str(row.lost_days),
                "" if row.rate_bp is None else str(row.rate_bp),
            ]
            for row in report.carers
        ],
    )
