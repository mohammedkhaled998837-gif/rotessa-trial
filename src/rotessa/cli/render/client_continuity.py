"""Client continuity, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_continuity import ClientContinuityReport


def client_continuity_text(report: ClientContinuityReport) -> str:
    """New carers first, because that is the client whose care is changing."""
    body = listing(
        report.rows,
        "No care was delivered in that window.",
        ["Client", "Name", "Visits", "Carers", "Most visits", "Share", "New carers"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.visits),
            str(row.carers),
            row.top_carer_reference,
            f"{row.top_share_bp / 100:.0f}%",
            str(row.new_carers),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits across {report.clients} clients, "
        f"{report.new_carers} of them by a carer the client had not had before"
    )


def client_continuity_csv(report: ClientContinuityReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "visits",
            "carers",
            "top_carer_reference",
            "top_carer_visits",
            "top_share_bp",
            "new_carers",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.visits),
                str(row.carers),
                row.top_carer_reference,
                str(row.top_carer_visits),
                str(row.top_share_bp),
                str(row.new_carers),
            ]
            for row in report.rows
        ],
    )
