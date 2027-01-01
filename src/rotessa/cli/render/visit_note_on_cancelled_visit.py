"""Notes recorded on a cancelled visit."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_note_on_cancelled_visit import NoteOnCancelledVisitReport


def visit_note_on_cancelled_visit_table(report: NoteOnCancelledVisitReport) -> ReportTable:
    """By the day of the visit."""
    return ReportTable(
        fields=["note_id", "visit_id", "client_reference", "visit_date", "recorded_at"],
        rows=[
            (
                row.note_id,
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.recorded_at.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Day", "Client", "Recorded"],
        empty="No note is recorded on a visit that was cancelled.",
        total=(
            f"{report.notes} notes on {report.visits} cancelled visits say a carer was there "
            "on a day the rota says nobody went"
        ),
        display_rows=[
            [
                row.visit_date.isoformat(),
                row.client_reference,
                row.recorded_at.strftime("%Y-%m-%d %H:%M"),
            ]
            for row in report.rows
        ],
    )
