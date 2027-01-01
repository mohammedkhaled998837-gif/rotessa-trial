"""Carers nobody has supervised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_never import SupervisionNever


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def supervision_never_table(report: SupervisionNever) -> ReportTable:
    """Every active carer nobody has supervised."""
    return ReportTable(
        fields=["carer_reference"],
        rows=[(row.carer_reference,) for row in report.rows],
        headings=["Carer"],
        empty="Every active carer has a supervision on record.",
        total=(
            f"{report.carers} of {report.carers_on_books} active carers have no supervision "
            f"as of {report.as_of.isoformat()} ({_share(report.share)} of the books)"
        ),
    )
