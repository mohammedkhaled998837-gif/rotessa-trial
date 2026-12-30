"""The pay behind each client's care, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_cost import ClientCostReport


def client_cost_text(report: ClientCostReport) -> str:
    """Each client's delivered hours, the pay they took, and what an hour cost."""
    body = listing(
        report.clients,
        "No delivered care in the window.",
        ["Client", "Name", "Hours", "Pay", "Cost per hour"],
        lambda row: [
            row.client_reference,
            row.client_name,
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.cost_cents),
            money(row.cost_per_hour_cents),
        ],
    )
    hours = f"{report.minutes // 60}h {report.minutes % 60:02d}m"
    return f"{body}\n  {hours} delivered for {money(report.cost_cents)} of pay"


def client_cost_csv(report: ClientCostReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "minutes", "cost_cents", "cost_per_hour_cents"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.minutes),
                str(row.cost_cents),
                str(row.cost_per_hour_cents),
            ]
            for row in report.clients
        ],
    )
