"""What an hour of care costs, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.unit_cost import UnitCost, UnitCostMonth


def unit_cost_text(figure: UnitCost) -> str:
    """The window's pay, the care it delivered, and the hour that came out of it."""
    lines = [
        ["Pay in the window", money(figure.cost_cents)],
        ["Minutes delivered", str(figure.delivered_minutes)],
        ["Cost of a delivered hour", money(figure.cost_per_hour_cents)],
    ]
    return listing(lines, "No pay or care in the window.", ["Line", "Value"], lambda row: list(row))


def unit_cost_csv(figure: UnitCost) -> str:
    """The same lines as a file, one per line."""
    return csv_text(
        ["line", "value"],
        [
            ["cost", decimal_cents(figure.cost_cents)],
            ["delivered_minutes", str(figure.delivered_minutes)],
            ["cost_per_hour", decimal_cents(figure.cost_per_hour_cents)],
        ],
    )


def unit_cost_month_text(months: Sequence[UnitCostMonth]) -> str:
    """The month by month trend: what was paid, what was delivered, what an hour cost."""
    return listing(
        months,
        "No months in the window.",
        ["Month", "Pay", "Minutes", "Cost per hour"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.cost_cents),
            str(month.delivered_minutes),
            money(month.cost_per_hour_cents) if month.delivered_minutes else "-",
        ],
    )


def unit_cost_month_csv(months: Sequence[UnitCostMonth]) -> str:
    """The same months as a file, one row each."""
    return csv_text(
        ["month", "cost", "delivered_minutes", "cost_per_hour"],
        [
            [
                month.month_start.isoformat()[:7],
                decimal_cents(month.cost_cents),
                str(month.delivered_minutes),
                decimal_cents(month.cost_per_hour_cents),
            ]
            for month in months
        ],
    )
