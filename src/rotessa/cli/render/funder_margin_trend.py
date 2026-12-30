"""What each contract made, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_margin_trend import FunderMarginTrend


def funder_margin_trend_text(report: FunderMarginTrend) -> str:
    """Each contract's months, the contract's own months read together."""
    body = listing(
        report.rows,
        "No contract had money in the window.",
        ["Contract", "Month", "Billed", "Pay", "Left"],
        lambda row: [
            row.funder_reference,
            row.month_start.isoformat()[:7],
            money(row.billed_cents),
            money(row.pay_cents),
            money(row.margin_cents),
        ],
    )
    return f"{body}\n  {money(report.margin_cents)} left across {report.funders} contracts"


def funder_margin_trend_csv(report: FunderMarginTrend) -> str:
    """The same rows as a file, one contract and month each."""
    return csv_text(
        ["funder_reference", "month", "billed_cents", "pay_cents", "margin_cents"],
        [
            [
                row.funder_reference,
                row.month_start.isoformat()[:7],
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
            ]
            for row in report.rows
        ],
    )
