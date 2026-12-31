"""Lapsed carer documents, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_lapsed import CredentialLapsed
from rotessa.domain.credentials import label


def credential_lapsed_text(report: CredentialLapsed) -> str:
    """Every lapsed document, the longest lapsed first."""
    body = listing(
        report.rows,
        "No carer document has run out as of that day.",
        ["Carer", "Document", "Ran out", "Lapsed"],
        lambda row: [
            row.carer_reference,
            label(row.kind),
            row.expired_on.isoformat(),
            f"{row.lapsed_days}d",
        ],
    )
    return (
        f"{body}\n  {report.documents} documents have run out for {report.carers} carers as of "
        f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
    )


def credential_lapsed_csv(report: CredentialLapsed) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "expired_on", "lapsed_days"],
        [
            [
                row.carer_reference,
                row.kind,
                row.expired_on.isoformat(),
                str(row.lapsed_days),
            ]
            for row in report.rows
        ],
    )
