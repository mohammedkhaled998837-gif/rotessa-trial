"""Funders with no weekly cap, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_no_cap import FunderNoCap


def funder_no_cap_table(report: FunderNoCap) -> ReportTable:
    """The most clients first."""
    return ReportTable(
        fields=["funder_reference", "funder_name", "clients"],
        rows=[
            (
                row.funder_reference,
                row.funder_name,
                row.clients,
            )
            for row in report.rows
        ],
        headings=["Funder", "Name", "Clients"],
        empty="Every funder has a weekly cap.",
        total=(f"{report.funders} funders have no weekly cap agreed"),
    )
