"""Funders with nothing issued, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_dormant import FunderDormant


def _share(value: float | None) -> str:
    """A share of the funders on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def funder_dormant_table(report: FunderDormant) -> ReportTable:
    """Every funder with nothing issued in the window."""
    return ReportTable(
        fields=["funder_reference"],
        rows=[(row.funder_reference,) for row in report.rows],
        headings=["Funder"],
        empty="Every funder on the books had an invoice issued in the window.",
        total=(
            f"{report.dormant} of {report.funders_on_books} funders issued nothing "
            f"({_share(report.share)} of the books)"
        ),
    )
