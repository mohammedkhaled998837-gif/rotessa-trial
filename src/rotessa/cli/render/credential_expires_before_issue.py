"""Carer documents that lapsed before they were issued."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_expires_before_issue import CredentialExpiresBeforeIssueReport
from rotessa.domain.credentials import label


def credential_expires_before_issue_table(
    report: CredentialExpiresBeforeIssueReport,
) -> ReportTable:
    """By the day the document was issued."""
    return ReportTable(
        fields=[
            "credential_id",
            "carer_reference",
            "kind",
            "issued_on",
            "expires_on",
            "days_short",
        ],
        rows=[
            (
                row.credential_id,
                row.carer_reference,
                row.kind,
                row.issued_on.isoformat(),
                row.expires_on.isoformat(),
                row.days_short,
            )
            for row in report.rows
        ],
        headings=["Issued", "Expires", "Carer", "Kind", "Days short"],
        empty="Every document runs out on or after the day it was issued.",
        total=(
            f"{report.documents} documents across {report.carers} carers run out before "
            "the day they were issued"
        ),
        display_rows=[
            [
                row.issued_on.isoformat(),
                row.expires_on.isoformat(),
                row.carer_reference,
                label(row.kind),
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
