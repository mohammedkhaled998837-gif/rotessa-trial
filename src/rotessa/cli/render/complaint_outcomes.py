"""How the complaints a period took in ended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_outcomes import ComplaintSummary


def complaint_outcomes_text(summary: ComplaintSummary) -> str:
    """Each outcome with the complaints it closed, and the window underneath."""
    body = listing(
        summary.outcomes,
        "No complaints were received in the window.",
        ["Outcome", "Complaints", "Average days to close"],
        lambda row: [row.outcome, str(row.complaints), str(row.average_days)],
    )
    return (
        f"{body}\n  {summary.received} received, {summary.closed} closed "
        f"({summary.closed_bp / 100:.1f}%), {summary.average_days_to_close} days on average"
    )


def complaint_outcomes_csv(summary: ComplaintSummary) -> str:
    """The same rows as a file, one outcome each."""
    return csv_text(
        ["outcome", "complaints", "average_days_to_close"],
        [[row.outcome, str(row.complaints), str(row.average_days)] for row in summary.outcomes],
    )
