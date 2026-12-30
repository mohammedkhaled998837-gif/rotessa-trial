"""How much training was completed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_trend import TrainingTrend


def training_trend_text(report: TrainingTrend) -> str:
    """Each month's certificates, carers and courses."""
    body = listing(
        report.rows,
        "No training was completed in the window.",
        ["Month", "Certificates", "Carers", "Courses"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.certificates),
            str(row.carers),
            str(row.courses),
        ],
    )
    return (
        f"{body}\n  {report.certificates} certificates completed across {len(report.rows)} months"
    )


def training_trend_csv(report: TrainingTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "certificates", "carers", "courses"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.certificates),
                str(row.carers),
                str(row.courses),
            ]
            for row in report.rows
        ],
    )
