"""What each client's care consisted of, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_tasks import ClientTaskReport


def client_tasks_table(report: ClientTaskReport) -> ReportTable:
    """Each client's tasks, longest first within a client."""
    return ReportTable(
        fields=["client", "name", "task", "visits", "minutes"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.task,
                row.visits,
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Task", "Visits", "Hours"],
        empty="No delivered care in the window.",
        total=(f"{report.visits} visits across {report.clients} clients"),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                row.task,
                str(row.visits),
                signed_hours(row.minutes),
            ]
            for row in report.rows
        ],
    )
