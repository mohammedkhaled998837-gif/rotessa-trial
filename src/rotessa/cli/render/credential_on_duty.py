"""Visits on a lapsed document, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credential_on_duty import CredentialOnDuty
from rotessa.domain.credentials import label


def credential_on_duty_text(report: CredentialOnDuty) -> str:
    """Every visit on a lapsed document, the earliest first."""
    body = listing(
        report.rows,
        "No visit was booked to a carer with a lapsed document.",
        ["Visit", "Carer", "Day", "Document", "Ran out"],
        lambda row: [
            row.visit_id,
            row.carer_reference,
            row.visit_date.isoformat(),
            label(row.kind),
            row.expired_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.visits} visits went to {report.carers} carers with a lapsed document"


def credential_on_duty_csv(report: CredentialOnDuty) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "carer_reference", "visit_date", "kind", "expired_on"],
        [
            [
                row.visit_id,
                row.carer_reference,
                row.visit_date.isoformat(),
                row.kind,
                row.expired_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
