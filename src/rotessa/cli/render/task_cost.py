"""What each kind of care cost in pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.task_cost import TaskCosts


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def task_cost_text(report: TaskCosts) -> str:
    """Each kind of care, the care delivered and what an hour of it cost."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Care", "Visits", "Hours", "Pay", "An hour"],
        lambda row: [
            row.task,
            str(row.visits),
            _hours(row.delivered_minutes),
            money(row.pay_cents),
            "-" if row.cost_per_hour_cents is None else money(row.cost_per_hour_cents),
        ],
    )
    across = report.cost_per_hour_cents
    return (
        f"{body}\n  {_hours(report.delivered_minutes)} hours delivered for "
        f"{money(report.pay_cents)} of pay, "
        f"{'-' if across is None else money(across)} an hour across the window"
    )


def task_cost_csv(report: TaskCosts) -> str:
    """The same rows as a file, one kind of care each."""
    return csv_text(
        ["task", "visits", "delivered_minutes", "pay_cents", "cost_per_hour_cents"],
        [
            [
                row.task,
                str(row.visits),
                str(row.delivered_minutes),
                str(row.pay_cents),
                "" if row.cost_per_hour_cents is None else str(row.cost_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
