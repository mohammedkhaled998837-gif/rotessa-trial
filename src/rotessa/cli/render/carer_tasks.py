"""What kind of care each carer delivers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_tasks import CarerTaskReport


def carer_tasks_table(report: CarerTaskReport) -> ReportTable:
    """Each carer's tasks, longest first within a carer."""
    return ReportTable(
        fields=["carer", "name", "task", "visits", "minutes"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.task,
                row.visits,
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Task", "Visits", "Hours"],
        empty="No delivered care in the window.",
        total=(f"{report.visits} visits across {report.carers} carers"),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                row.task,
                str(row.visits),
                signed_hours(row.minutes),
            ]
            for row in report.rows
        ],
    )
