"""Clients with nobody to ring, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_no_contact import ClientNoContact


def client_no_contact_table(report: ClientNoContact) -> ReportTable:
    """By reference."""
    return ReportTable(
        fields=["client_reference", "client_name", "funder_reference", "contacts"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.contacts,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Funder", "Contacts"],
        empty="Every active client has somebody to ring.",
        total=(
            f"{report.clients} of {report.active_clients} active clients have no "
            f"emergency contact ({report.share}%)"
        ),
    )
