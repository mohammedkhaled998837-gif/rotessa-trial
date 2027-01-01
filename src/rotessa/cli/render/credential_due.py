"""Carer documents due soon, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_due import CredentialDue
from rotessa.domain.credentials import label


def credential_due_table(report: CredentialDue) -> ReportTable:
    """Every document due inside the horizon, the soonest first."""
    return ReportTable(
        fields=["carer_reference", "kind", "expires_on", "days_left"],
        rows=[
            (
                row.carer_reference,
                row.kind,
                row.expires_on.isoformat(),
                row.days_left,
            )
            for row in report.rows
        ],
        headings=["Carer", "Document", "Runs out", "Days left"],
        empty=f"No document runs out in the next {report.horizon_days} days.",
        total=(
            f"{report.documents} documents run out for {report.carers} carers inside "
            f"{report.horizon_days} days of {report.as_of.isoformat()}"
        ),
        display_rows=[
            [
                row.carer_reference,
                label(row.kind),
                row.expires_on.isoformat(),
                str(row.days_left),
            ]
            for row in report.rows
        ],
    )
