"""What kind of care each carer delivers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_tasks import CarerTaskReport


def carer_tasks_text(report: CarerTaskReport) -> str:
    """Each carer's tasks, longest first within a carer."""
    body = listing(
        report.rows,
        "No delivered care in the window.",
        ["Carer", "Name", "Task", "Visits", "Hours"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.task,
            str(row.visits),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
        ],
    )
    return f"{body}\n  {report.visits} visits across {report.carers} carers"


def carer_tasks_csv(report: CarerTaskReport) -> str:
    """The same rows as a file, one carer and task each."""
    return csv_text(
        ["carer", "name", "task", "visits", "minutes"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.task,
                str(row.visits),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
