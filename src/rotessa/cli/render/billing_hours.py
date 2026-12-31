"""Delivered hours against billed hours, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.billing_hours import BillingHours


def billing_hours_text(report: BillingHours) -> str:
    """Each month's delivered minutes, billed minutes and the gap between them."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Delivered", "Billed", "Gap"],
        lambda month: [
            month.month_start.isoformat()[:7],
            signed_hours(month.delivered_minutes),
            signed_hours(month.billed_minutes),
            signed_hours(month.gap_minutes),
        ],
    )
    return (
        f"{body}\n  {signed_hours(report.delivered_minutes)}h delivered, "
        f"{signed_hours(report.billed_minutes)}h billed in the window"
    )


def billing_hours_csv(report: BillingHours) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "delivered_minutes", "billed_minutes", "gap_minutes", "gap_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.delivered_minutes),
                str(month.billed_minutes),
                str(month.gap_minutes),
                str(month.gap_bp),
            ]
            for month in report.months
        ],
    )
