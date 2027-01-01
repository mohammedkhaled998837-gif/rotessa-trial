"""Clients with no postcode, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_no_postcode import ClientNoPostcode


def client_no_postcode_table(report: ClientNoPostcode) -> ReportTable:
    """The clients, by reference."""
    return ReportTable(
        fields=["client_reference", "client_name", "funder_reference", "address_line1", "city"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.address_line1,
                row.city,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Funder", "Address", "Town"],
        empty="Every addressed client has a postcode.",
        total=(
            f"{report.clients} of {report.addressed_clients} addressed clients have no postcode"
        ),
    )
