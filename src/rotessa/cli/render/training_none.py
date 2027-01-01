"""Carers with no training, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_none import TrainingNone


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def training_none_table(report: TrainingNone) -> ReportTable:
    """Every active carer with nothing on the training record."""
    return ReportTable(
        fields=["carer_reference"],
        rows=[(row.carer_reference,) for row in report.rows],
        headings=["Carer"],
        empty="Every active carer has training on record.",
        total=(
            f"{report.carers} of {report.carers_on_books} active carers have no training "
            f"on record ({_share(report.share)} of the books)"
        ),
    )
