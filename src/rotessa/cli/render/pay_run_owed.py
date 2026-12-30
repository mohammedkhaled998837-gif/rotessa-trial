"""Unpaid pay periods, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_run_owed import PayRunOwed


def pay_run_owed_text(report: PayRunOwed) -> str:
    """Every unpaid period, the oldest first."""
    body = listing(
        report.rows,
        "No pay period is unpaid as of that day.",
        ["Period ends", "Carers", "Hours", "Owed", "Waiting"],
        lambda row: [
            row.period_end.isoformat(),
            str(row.carers),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.owed_cents),
            f"{row.waiting_days}d",
        ],
    )
    return (
        f"{body}\n  {report.periods} periods unpaid, {money(report.owed_cents)} owed as of "
        f"{report.as_of.isoformat()}, the longest wait {report.longest_wait} days"
    )


def pay_run_owed_csv(report: PayRunOwed) -> str:
    """The same rows as a file."""
    return csv_text(
        ["period_start", "period_end", "carers", "minutes", "owed_cents", "waiting_days"],
        [
            [
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                str(row.carers),
                str(row.minutes),
                str(row.owed_cents),
                str(row.waiting_days),
            ]
            for row in report.rows
        ],
    )
