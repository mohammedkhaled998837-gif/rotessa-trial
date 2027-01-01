"""Client continuity, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_continuity import ClientContinuityReport


def client_continuity_table(report: ClientContinuityReport) -> ReportTable:
    """New carers first, because that is the client whose care is changing."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "visits",
            "carers",
            "top_carer_reference",
            "top_carer_visits",
            "top_share_bp",
            "new_carers",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.visits,
                row.carers,
                row.top_carer_reference,
                row.top_carer_visits,
                row.top_share_bp,
                row.new_carers,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Visits", "Carers", "Most visits", "Share", "New carers"],
        empty="No care was delivered in that window.",
        total=(
            f"{report.visits} visits across {report.clients} clients, "
            f"{report.new_carers} of them by a carer the client had not had before"
        ),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                str(row.carers),
                row.top_carer_reference,
                f"{row.top_share_bp / 100:.0f}%",
                str(row.new_carers),
            ]
            for row in report.rows
        ],
    )
