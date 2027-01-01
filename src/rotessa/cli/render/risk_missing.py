"""Clients missing a risk assessment, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.risk_missing import RiskMissing


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def risk_missing_table(report: RiskMissing) -> ReportTable:
    """Every client with no assessment of the kind."""
    return ReportTable(
        fields=["client_reference"],
        rows=[(row.client_reference,) for row in report.rows],
        headings=["Client"],
        empty=f"Every client has a {report.kind} assessment on record.",
        total=(
            f"{report.clients} of {report.clients_on_books} clients have no "
            f"{report.kind} assessment ({_share(report.share)} of the books)"
        ),
    )
