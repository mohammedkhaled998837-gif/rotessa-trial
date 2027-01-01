"""Clients with nothing in the window, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_inactive import ClientInactive


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def client_inactive_table(report: ClientInactive) -> ReportTable:
    """Every client with nothing in the window."""
    return ReportTable(
        fields=["client_reference"],
        rows=[(row.client_reference,) for row in report.rows],
        headings=["Client"],
        empty="Every client on the books had a visit in the window.",
        total=(
            f"{report.inactive} of {report.clients_on_books} clients had nothing "
            f"({_share(report.share)} of the books)"
        ),
    )
