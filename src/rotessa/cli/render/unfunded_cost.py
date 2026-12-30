"""The care beyond each cap, priced, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.unfunded_cost import UnfundedCostReport


def unfunded_cost_text(report: UnfundedCostReport) -> str:
    """Each client's minutes beyond the cap and what they were worth."""
    body = listing(
        report.clients,
        "No care beyond a cap in the window.",
        ["Client", "Funder", "Invoices", "Minutes", "Value"],
        lambda row: [
            row.client_reference,
            row.funder_reference,
            str(row.invoices),
            str(row.minutes),
            money(row.value_cents),
        ],
    )
    return (
        f"{body}\n  {report.minutes} minutes beyond the caps, "
        f"{money(report.value_cents)} nobody was asked for"
    )


def unfunded_cost_csv(report: UnfundedCostReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "funder", "invoices", "minutes", "value_cents"],
        [
            [
                row.client_reference,
                row.funder_reference,
                str(row.invoices),
                str(row.minutes),
                str(row.value_cents),
            ]
            for row in report.clients
        ],
    )
