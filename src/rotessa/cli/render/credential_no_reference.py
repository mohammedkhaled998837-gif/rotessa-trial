"""Clearances with no number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_no_reference import CredentialNoReference
from rotessa.domain.credentials import label


def credential_no_reference_table(report: CredentialNoReference) -> ReportTable:
    """By carer."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "kind", "issued_on"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.issued_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Kind", "Issued"],
        empty="Every clearance carries its number.",
        total=(f"{report.credentials} clearances carry no reference number"),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                label(row.kind),
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
