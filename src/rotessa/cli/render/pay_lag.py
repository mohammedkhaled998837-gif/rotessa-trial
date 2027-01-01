"""How long carers wait to be paid, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_lag import PayLag


def pay_lag_table(report: PayLag) -> ReportTable:
    """Each month's runs, how many were paid and how long they took."""
    return ReportTable(
        fields=["month", "runs", "paid", "unpaid", "average_days"],
        rows=[
            (
                month.month_start.isoformat()[:7],
                month.runs,
                month.paid,
                month.unpaid,
                month.average_days,
            )
            for month in report.months
        ],
        headings=["Month", "Runs", "Paid", "Unpaid", "Days to pay"],
        empty="No months in the window.",
        total=(f"{report.unpaid} runs unpaid, {report.average_days} days on average"),
        display_rows=[
            [
                month.month_start.isoformat()[:7],
                str(month.runs),
                str(month.paid),
                str(month.unpaid),
                "-" if month.paid == 0 else str(month.average_days),
            ]
            for month in report.months
        ],
    )
