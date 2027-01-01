"""Clearances with no expiry, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_no_expiry import CredentialNoExpiry
from rotessa.domain.credentials import label


def credential_no_expiry_table(report: CredentialNoExpiry) -> ReportTable:
    """By carer."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "kind", "reference", "issued_on"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.reference,
                row.issued_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Kind", "Reference", "Issued"],
        empty="Every clearance carries an expiry date.",
        total=(f"{report.credentials} clearances on {report.carers} carers carry no expiry date"),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                label(row.kind),
                row.reference,
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
