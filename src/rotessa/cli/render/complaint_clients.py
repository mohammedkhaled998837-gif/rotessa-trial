"""Which clients the complaints are about, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_clients import ComplaintClients


def complaint_clients_text(report: ComplaintClients) -> str:
    """Each client, the complaints they drew and how many were upheld."""
    body = listing(
        report.rows,
        "No complaint named a client in the window.",
        ["Client", "Complaints", "Upheld"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            str(row.complaints),
            str(row.upheld),
        ],
    )
    return (
        f"{body}\n  {report.complaints} complaints across {report.clients} clients, "
        f"{report.unnamed} about nobody in particular"
    )


def complaint_clients_csv(report: ComplaintClients) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client_reference", "client_name", "complaints", "upheld"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.complaints),
                str(row.upheld),
            ]
            for row in report.rows
        ],
    )
