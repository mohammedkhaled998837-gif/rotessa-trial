"""How much of the delivered care each carer did, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_hours_share import CarerHoursShare


def carer_hours_share_text(report: CarerHoursShare) -> str:
    """Each carer's visits, delivered hours and share of the rota."""
    body = listing(
        report.carers,
        "No delivered care in the window.",
        ["Carer", "Name", "Visits", "Hours", "Share"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.visits),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            f"{report.share_bp(row) / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {report.visits} visits, {report.minutes // 60}h "
        f"{report.minutes % 60:02d}m delivered"
    )


def carer_hours_share_csv(report: CarerHoursShare) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "visits", "minutes", "share_bp"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.visits),
                str(row.minutes),
                str(report.share_bp(row)),
            ]
            for row in report.carers
        ],
    )
