"""Clearances with no number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_no_reference import CredentialNoReference
from rotessa.domain.credentials import label


def credential_no_reference_text(report: CredentialNoReference) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every clearance carries its number.",
        ["Carer", "Name", "Kind", "Issued"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            label(row.kind),
            row.issued_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.credentials} clearances carry no reference number"


def credential_no_reference_csv(report: CredentialNoReference) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "kind", "issued_on"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
