"""How many clients each contract carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_clients import FunderClients


def funder_clients_table(report: FunderClients) -> ReportTable:
    """Each contract's clients, the week they ask for and what an average client is worth."""
    return ReportTable(
        fields=[
            "funder_reference",
            "funder_name",
            "clients",
            "weekly_minutes",
            "weekly_value_cents",
            "average_weekly_value_cents",
        ],
        rows=[
            (
                row.funder_reference,
                row.funder_name,
                row.clients,
                row.weekly_minutes,
                row.weekly_value_cents,
                row.average_weekly_value_cents,
            )
            for row in report.rows
        ],
        headings=["Contract", "Clients", "A week", "Worth", "Each"],
        empty="No contracts on the books.",
        total=(
            f"{report.clients} clients across {len(report.rows)} contracts, "
            f"{money(report.weekly_value_cents)} a week of planned care"
        ),
        display_rows=[
            [
                f"{row.funder_name} ({row.funder_reference})",
                str(row.clients),
                signed_hours(row.weekly_minutes),
                money(row.weekly_value_cents),
                money(row.average_weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
