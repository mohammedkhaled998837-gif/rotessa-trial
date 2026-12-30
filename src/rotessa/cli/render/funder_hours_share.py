"""How much of the delivered care each contract carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_hours_share import FunderHoursShare


def funder_hours_share_text(report: FunderHoursShare) -> str:
    """Each funder's visits, delivered hours and share of the rota."""
    body = listing(
        report.funders,
        "No delivered care in the window.",
        ["Funder", "Visits", "Hours", "Share"],
        lambda row: [
            row.funder_reference,
            str(row.visits),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            f"{report.share_bp(row) / 100:.1f}%",
        ],
    )
    return f"{body}\n  {report.visits} visits, {report.minutes // 60}h delivered"


def funder_hours_share_csv(report: FunderHoursShare) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "visits", "minutes", "share_bp"],
        [
            [row.funder_reference, str(row.visits), str(row.minutes), str(report.share_bp(row))]
            for row in report.funders
        ],
    )
