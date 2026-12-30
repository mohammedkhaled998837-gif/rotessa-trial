"""Who is holding the supervision conversations, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervisor_load import SupervisorLoadReport


def supervisor_load_text(report: SupervisorLoadReport) -> str:
    """Each supervisor's conversations and the carers they covered."""
    body = listing(
        report.supervisors,
        "No supervision conversation in the window.",
        ["Supervisor", "Conversations", "Carers"],
        lambda row: [row.supervisor, str(row.conversations), str(row.carers)],
    )
    return f"{body}\n  {report.conversations} conversations across the window"


def supervisor_load_csv(report: SupervisorLoadReport) -> str:
    """The same rows as a file, one supervisor each."""
    return csv_text(
        ["supervisor", "conversations", "carers"],
        [[row.supervisor, str(row.conversations), str(row.carers)] for row in report.supervisors],
    )
