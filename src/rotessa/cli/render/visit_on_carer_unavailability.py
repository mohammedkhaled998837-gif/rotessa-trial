"""Visits booked on a day their carer cannot work."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_on_carer_unavailability import VisitOnUnavailabilityReport


def visit_on_carer_unavailability_table(report: VisitOnUnavailabilityReport) -> ReportTable:
    """By day."""
    return ReportTable(
        fields=[
            "visit_id",
            "visit_date",
            "carer_reference",
            "client_reference",
            "starts_on",
            "ends_on",
            "reason",
        ],
        rows=[
            (
                row.visit_id,
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.reason,
            )
            for row in report.rows
        ],
        headings=["Day", "Carer", "Client", "Unavailable from", "To", "Reason"],
        empty="Every visit is booked on a day its carer can work.",
        total=(
            f"{report.visits} visits across {report.carers} carers and "
            f"{report.clients} clients are booked on a day the carer cannot work"
        ),
        display_rows=[
            [
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
