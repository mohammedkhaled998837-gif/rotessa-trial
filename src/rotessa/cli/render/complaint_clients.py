"""Which clients the complaints are about, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.complaint_clients import ComplaintClients


def complaint_clients_table(report: ComplaintClients) -> ReportTable:
    """Each client, the complaints they drew and how many were upheld."""
    return ReportTable(
        fields=["client_reference", "client_name", "complaints", "upheld"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.complaints,
                row.upheld,
            )
            for row in report.rows
        ],
        headings=["Client", "Complaints", "Upheld"],
        empty="No complaint named a client in the window.",
        total=(
            f"{report.complaints} complaints across {report.clients} clients, "
            f"{report.unnamed} about nobody in particular"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                str(row.complaints),
                str(row.upheld),
            ]
            for row in report.rows
        ],
    )
