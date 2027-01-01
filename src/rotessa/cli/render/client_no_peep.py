"""Active clients with no evacuation plan, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_no_peep import ClientNoPeep


def client_no_peep_table(report: ClientNoPeep) -> ReportTable:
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
        empty="Every active client has an evacuation plan.",
        total=(
            f"{report.clients} of {report.active_clients} active clients have no "
            f"evacuation plan ({report.share}%)"
        ),
    )
