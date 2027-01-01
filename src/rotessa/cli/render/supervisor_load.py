"""Who is holding the supervision conversations, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervisor_load import SupervisorLoadReport


def supervisor_load_table(report: SupervisorLoadReport) -> ReportTable:
    """Each supervisor's conversations and the carers they covered."""
    return ReportTable(
        fields=["supervisor", "conversations", "carers"],
        rows=[
            (
                row.supervisor,
                row.conversations,
                row.carers,
            )
            for row in report.supervisors
        ],
        headings=["Supervisor", "Conversations", "Carers"],
        empty="No supervision conversation in the window.",
        total=(f"{report.conversations} conversations across the window"),
    )
