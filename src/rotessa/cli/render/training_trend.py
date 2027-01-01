"""How much training was completed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_trend import TrainingTrend


def training_trend_table(report: TrainingTrend) -> ReportTable:
    """Each month's certificates, carers and courses."""
    return ReportTable(
        fields=["month", "certificates", "carers", "courses"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.certificates,
                row.carers,
                row.courses,
            )
            for row in report.rows
        ],
        headings=["Month", "Certificates", "Carers", "Courses"],
        empty="No training was completed in the window.",
        total=(f"{report.certificates} certificates completed across {len(report.rows)} months"),
    )
