"""Clients with no number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_no_telephone import ClientNoTelephone


def client_no_telephone_table(report: ClientNoTelephone) -> ReportTable:
    """By reference."""
    return ReportTable(
        fields=["client_reference", "client_name", "funder_reference"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.funder_reference,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Funder"],
        empty="Every active client has a number.",
        total=(
            f"{report.clients} of {report.active_clients} active clients have no "
            f"telephone number ({report.share}%)"
        ),
    )
