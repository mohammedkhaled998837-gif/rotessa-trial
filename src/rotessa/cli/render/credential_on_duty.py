"""Visits on a lapsed document, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_on_duty import CredentialOnDuty
from rotessa.domain.credentials import label


def credential_on_duty_table(report: CredentialOnDuty) -> ReportTable:
    """Every visit on a lapsed document, the earliest first."""
    return ReportTable(
        fields=["visit_id", "carer_reference", "visit_date", "kind", "expired_on"],
        rows=[
            (
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                row.kind,
                row.expired_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Visit", "Carer", "Day", "Document", "Ran out"],
        empty="No visit was booked to a carer with a lapsed document.",
        total=(f"{report.visits} visits went to {report.carers} carers with a lapsed document"),
        display_rows=[
            [
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                label(row.kind),
                row.expired_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
