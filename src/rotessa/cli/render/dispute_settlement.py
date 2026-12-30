"""Cleared funder queries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_settlement import DisputeSettlement


def _average(value: float | None) -> str:
    """An average wait in days, or a dash when nothing cleared."""
    return "-" if value is None else f"{value:.1f}"


def dispute_settlement_text(report: DisputeSettlement) -> str:
    """The months of the window and what each cleared."""
    body = listing(
        report.months,
        "No query was cleared in the window.",
        ["Month", "Cleared", "Money released", "Average wait", "Longest wait"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.settled),
            money(month.amount_cents),
            _average(month.average_wait),
            f"{month.longest_wait}d",
        ],
    )
    return (
        f"{body}\n  {money(report.amount_cents)} released, the longest wait "
        f"{report.longest_wait} days"
    )


def dispute_settlement_csv(report: DisputeSettlement) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "settled", "amount_cents", "average_wait_days", "longest_wait_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.settled),
                str(month.amount_cents),
                "" if month.average_wait is None else f"{month.average_wait:.1f}",
                str(month.longest_wait),
            ]
            for month in report.months
        ],
    )
