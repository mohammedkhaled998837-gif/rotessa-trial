"""Carers missing a course, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_missing import TrainingMissing


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def training_missing_table(report: TrainingMissing) -> ReportTable:
    """Every active carer with no record of the course."""
    return ReportTable(
        fields=["carer_reference"],
        rows=[(row.carer_reference,) for row in report.rows],
        headings=["Carer"],
        empty=f"Every active carer has done the {report.course} course.",
        total=(
            f"{report.carers} of {report.carers_on_books} active carers have no "
            f"{report.course} course on record ({_share(report.share)} of the books)"
        ),
    )
