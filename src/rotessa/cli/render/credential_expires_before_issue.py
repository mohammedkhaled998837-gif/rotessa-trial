"""Carer documents that lapsed before they were issued."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_expires_before_issue import CredentialExpiresBeforeIssueReport
from rotessa.domain.credentials import label


def credential_expires_before_issue_text(report: CredentialExpiresBeforeIssueReport) -> str:
    """By the day the document was issued."""
    body = listing(
        report.rows,
        "Every document runs out on or after the day it was issued.",
        ["Issued", "Expires", "Carer", "Kind", "Days short"],
        lambda row: [
            row.issued_on.isoformat(),
            row.expires_on.isoformat(),
            row.carer_reference,
            label(row.kind),
            str(row.days_short),
        ],
    )
    return (
        f"{body}\n  {report.documents} documents across {report.carers} carers run out before "
        "the day they were issued"
    )


def credential_expires_before_issue_csv(report: CredentialExpiresBeforeIssueReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["credential_id", "carer_reference", "kind", "issued_on", "expires_on", "days_short"],
        [
            [
                row.credential_id,
                row.carer_reference,
                row.kind,
                row.issued_on.isoformat(),
                row.expires_on.isoformat(),
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
