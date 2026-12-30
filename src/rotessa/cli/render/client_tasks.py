"""What each client's care consisted of, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_tasks import ClientTaskReport


def client_tasks_text(report: ClientTaskReport) -> str:
    """Each client's tasks, longest first within a client."""
    body = listing(
        report.rows,
        "No delivered care in the window.",
        ["Client", "Name", "Task", "Visits", "Hours"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.task,
            str(row.visits),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
        ],
    )
    return f"{body}\n  {report.visits} visits across {report.clients} clients"


def client_tasks_csv(report: ClientTaskReport) -> str:
    """The same rows as a file, one client and task each."""
    return csv_text(
        ["client", "name", "task", "visits", "minutes"],
        [
            [
                row.client_reference,
                row.client_name,
                row.task,
                str(row.visits),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
