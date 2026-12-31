"""Carers missing a document, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_missing import CredentialMissing
from rotessa.domain.credentials import label


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def credential_missing_text(report: CredentialMissing) -> str:
    """Every active carer with no document of the kind asked for."""
    body = listing(
        report.rows,
        f"Every active carer has a {label(report.kind)} on record.",
        ["Carer"],
        lambda row: [row.carer_reference],
    )
    return (
        f"{body}\n  {report.carers} of {report.carers_on_books} active carers have no "
        f"{label(report.kind)} on record ({_share(report.share)} of the books)"
    )


def credential_missing_csv(report: CredentialMissing) -> str:
    """The same rows as a file."""
    return csv_text(["carer_reference"], [[row.carer_reference] for row in report.rows])
