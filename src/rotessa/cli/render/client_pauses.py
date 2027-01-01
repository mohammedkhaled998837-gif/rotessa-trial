"""How long each client's care was suspended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_pauses import PauseBook


def client_pauses_table(report: PauseBook) -> ReportTable:
    """Each client's pauses, the days they took and the visits they cancelled."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "pauses",
            "days",
            "longest_days",
            "cancelled_visits",
            "cancelled_minutes",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.pauses,
                row.days,
                row.longest_days,
                row.cancelled_visits,
                row.cancelled_minutes,
            )
            for row in report.rows
        ],
        headings=["Client", "Pauses", "Days", "Longest", "Cancelled", "Hours"],
        empty="No client's care paused in the window.",
        total=(
            f"{report.days} paused days across {len(report.rows)} clients, "
            f"{report.cancelled_visits} visits cancelled on them"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                str(row.pauses),
                str(row.days),
                f"{row.longest_days} days",
                str(row.cancelled_visits),
                signed_hours(row.cancelled_minutes),
            ]
            for row in report.rows
        ],
    )
