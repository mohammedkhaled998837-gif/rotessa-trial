"""Active carers with no credential, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_none import CredentialNone


def credential_none_text(report: CredentialNone) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active carer holds a credential.",
        ["Carer", "Name"],
        lambda row: [row.carer_reference, row.carer_name],
    )
    return (
        f"{body}\n  {report.carers} of {report.active_carers} active carers hold no "
        f"credential ({report.share}%)"
    )


def credential_none_csv(report: CredentialNone) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name"],
        [[row.carer_reference, row.carer_name] for row in report.rows],
    )
