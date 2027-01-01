"""Unpaid pay periods, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_run_owed import PayRunOwed


def pay_run_owed_table(report: PayRunOwed) -> ReportTable:
    """Every unpaid period, the oldest first."""
    return ReportTable(
        fields=["period_start", "period_end", "carers", "minutes", "owed_cents", "waiting_days"],
        rows=[
            (
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                row.carers,
                row.minutes,
                row.owed_cents,
                row.waiting_days,
            )
            for row in report.rows
        ],
        headings=["Period ends", "Carers", "Hours", "Owed", "Waiting"],
        empty="No pay period is unpaid as of that day.",
        total=(
            f"{report.periods} periods unpaid, {money(report.owed_cents)} owed as of "
            f"{report.as_of.isoformat()}, the longest wait {report.longest_wait} days"
        ),
        display_rows=[
            [
                row.period_end.isoformat(),
                str(row.carers),
                signed_hours(row.minutes),
                money(row.owed_cents),
                f"{row.waiting_days}d",
            ]
            for row in report.rows
        ],
    )
