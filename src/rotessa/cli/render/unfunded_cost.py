"""The care beyond each cap, priced, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.unfunded_cost import UnfundedCostReport


def unfunded_cost_table(report: UnfundedCostReport) -> ReportTable:
    """Each client's minutes beyond the cap and what they were worth."""
    return ReportTable(
        fields=["client", "funder", "invoices", "minutes", "value_cents"],
        rows=[
            (
                row.client_reference,
                row.funder_reference,
                row.invoices,
                row.minutes,
                row.value_cents,
            )
            for row in report.clients
        ],
        headings=["Client", "Funder", "Invoices", "Minutes", "Value"],
        empty="No care beyond a cap in the window.",
        total=(
            f"{report.minutes} minutes beyond the caps, "
            f"{money(report.value_cents)} nobody was asked for"
        ),
        display_rows=[
            [
                row.client_reference,
                row.funder_reference,
                str(row.invoices),
                str(row.minutes),
                money(row.value_cents),
            ]
            for row in report.clients
        ],
    )
