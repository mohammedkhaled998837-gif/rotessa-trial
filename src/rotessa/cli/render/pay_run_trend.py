"""How much pay the agency ran each month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_run_trend import PayRunTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}.{abs(minutes) % 60:02d}"


def pay_run_trend_text(report: PayRunTrend) -> str:
    """Each month's runs, the carers behind them and what they came to."""
    body = listing(
        report.rows,
        "No pay was run in the window.",
        ["Pay period / posting month", "Runs", "Carers", "Hours", "Voided", "Net cost", "Each"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.runs),
            str(row.carers),
            _hours(row.minutes),
            money(row.voided_cents),
            money(row.amount_cents),
            money(row.average_cents),
        ],
    )
    return f"{body}\n  {report.runs} runs across the window, {money(report.amount_cents)} net cost"


def pay_run_trend_csv(report: PayRunTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "runs", "carers", "minutes", "amount_cents", "average_cents"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.runs),
                str(row.carers),
                str(row.minutes),
                str(row.amount_cents),
                str(row.average_cents),
            ]
            for row in report.rows
        ],
    )
