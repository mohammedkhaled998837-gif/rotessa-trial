"""Clearances with no expiry, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_no_expiry import CredentialNoExpiry
from rotessa.domain.credentials import label


def credential_no_expiry_text(report: CredentialNoExpiry) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every clearance carries an expiry date.",
        ["Carer", "Name", "Kind", "Reference", "Issued"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            label(row.kind),
            row.reference,
            row.issued_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.credentials} clearances on {report.carers} carers carry no expiry date"
    )


def credential_no_expiry_csv(report: CredentialNoExpiry) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "kind", "reference", "issued_on"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.reference,
                row.issued_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
