"""What the planned care is worth by kind, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_task_value import PlanTaskValue


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def plan_task_value_text(report: PlanTaskValue) -> str:
    """Each kind of planned care, the week it takes and what it is worth."""
    body = listing(
        report.rows,
        "No plan asks for any care.",
        ["Care", "Clients", "A week", "Worth", "An hour"],
        lambda row: [
            row.task,
            str(row.clients),
            _hours(row.weekly_minutes),
            money(row.weekly_value_cents),
            "-" if row.value_per_hour_cents is None else money(row.value_per_hour_cents),
        ],
    )
    return (
        f"{body}\n  {_hours(report.weekly_minutes)} hours a week of planned care, "
        f"{money(report.weekly_value_cents)} a week"
    )


def plan_task_value_csv(report: PlanTaskValue) -> str:
    """The same rows as a file, one kind of care each."""
    return csv_text(
        ["task", "clients", "weekly_minutes", "weekly_value_cents", "value_per_hour_cents"],
        [
            [
                row.task,
                str(row.clients),
                str(row.weekly_minutes),
                str(row.weekly_value_cents),
                "" if row.value_per_hour_cents is None else str(row.value_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
