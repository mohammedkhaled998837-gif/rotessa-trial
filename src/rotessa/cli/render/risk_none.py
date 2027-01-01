"""Clients with no risk assessment, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.risk_none import RiskNone


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def risk_none_table(report: RiskNone) -> ReportTable:
    """Every client with nothing on the risk record."""
    return ReportTable(
        fields=["client_reference"],
        rows=[(row.client_reference,) for row in report.rows],
        headings=["Client"],
        empty="Every client has a risk assessment on record.",
        total=(
            f"{report.clients} of {report.clients_on_books} clients have no risk "
            f"assessment ({_share(report.share)} of the books)"
        ),
    )
