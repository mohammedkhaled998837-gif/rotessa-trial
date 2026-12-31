"""Carer documents due soon, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_due import CredentialDue
from rotessa.domain.credentials import label


def credential_due_text(report: CredentialDue) -> str:
    """Every document due inside the horizon, the soonest first."""
    body = listing(
        report.rows,
        f"No document runs out in the next {report.horizon_days} days.",
        ["Carer", "Document", "Runs out", "Days left"],
        lambda row: [
            row.carer_reference,
            label(row.kind),
            row.expires_on.isoformat(),
            str(row.days_left),
        ],
    )
    return (
        f"{body}\n  {report.documents} documents run out for {report.carers} carers inside "
        f"{report.horizon_days} days of {report.as_of.isoformat()}"
    )


def credential_due_csv(report: CredentialDue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "expires_on", "days_left"],
        [
            [
                row.carer_reference,
                row.kind,
                row.expires_on.isoformat(),
                str(row.days_left),
            ]
            for row in report.rows
        ],
    )
