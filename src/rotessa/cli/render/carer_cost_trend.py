"""What an hour of each carer's work cost, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_cost_trend import CarerCostTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def carer_cost_trend_text(report: CarerCostTrend) -> str:
    """Each carer's months, the carer's own months read together."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Carer", "Month", "Hours", "Pay", "An hour"],
        lambda row: [
            row.carer_reference,
            row.month_start.isoformat()[:7],
            _hours(row.delivered_minutes),
            money(row.pay_cents),
            "-" if row.cost_per_hour_cents is None else money(row.cost_per_hour_cents),
        ],
    )
    return f"{body}\n  {money(report.pay_cents)} of pay across the window"


def carer_cost_trend_csv(report: CarerCostTrend) -> str:
    """The same rows as a file, one carer and month each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "month",
            "delivered_minutes",
            "pay_cents",
            "cost_per_hour_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.month_start.isoformat()[:7],
                str(row.delivered_minutes),
                str(row.pay_cents),
                "" if row.cost_per_hour_cents is None else str(row.cost_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
