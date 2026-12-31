"""What each kind of care earns over its pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.cli.render.unpaid_care import unpaid_care_line
from rotessa.domain.task_margin import TaskMargins


def task_margin_text(report: TaskMargins) -> str:
    """Each kind of care, what it earned, what it cost and what an hour left."""
    body = listing(
        report.rows,
        "No care was delivered in the window.",
        ["Care", "Hours", "Earned", "Pay", "An hour"],
        lambda row: [
            row.task,
            signed_hours(row.delivered_minutes),
            money(row.billed_cents),
            money(row.pay_cents),
            "-" if row.margin_per_hour_cents is None else money(row.margin_per_hour_cents),
        ],
    )
    return (
        f"{body}\n  {money(report.margin_cents)} left across the kinds of care"
        f"\n{unpaid_care_line(report.unfunded_minutes)}"
    )


def task_margin_csv(report: TaskMargins) -> str:
    """The same rows as a file, one kind of care each."""
    return csv_text(
        [
            "task",
            "delivered_minutes",
            "billed_cents",
            "pay_cents",
            "margin_cents",
            "margin_per_hour_cents",
        ],
        [
            [
                row.task,
                str(row.delivered_minutes),
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                "" if row.margin_per_hour_cents is None else str(row.margin_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
