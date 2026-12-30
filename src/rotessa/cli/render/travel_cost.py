"""The paid time between visits, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.travel_cost import TravelCostReport


def travel_cost_text(report: TravelCostReport) -> str:
    """Each carer's days, visits, paid gaps and what the gaps cost."""
    body = listing(
        report.carers,
        "No carer worked in the window.",
        ["Carer", "Name", "Days", "Visits", "Gap minutes", "Gap a day", "Cost"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.days),
            str(row.visits),
            str(row.gap_minutes),
            str(row.gap_a_day_minutes),
            money(row.cost_cents),
        ],
    )
    return f"{body}\n  {report.gap_minutes} paid minutes between visits, {money(report.cost_cents)}"


def travel_cost_csv(report: TravelCostReport) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "days", "visits", "gap_minutes", "cost_cents"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.days),
                str(row.visits),
                str(row.gap_minutes),
                str(row.cost_cents),
            ]
            for row in report.carers
        ],
    )
