"""Lapsed carer documents, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_lapsed import CredentialLapsed
from rotessa.domain.credentials import label


def credential_lapsed_table(report: CredentialLapsed) -> ReportTable:
    """Every lapsed document, the longest lapsed first."""
    return ReportTable(
        fields=["carer_reference", "kind", "expired_on", "lapsed_days"],
        rows=[
            (
                row.carer_reference,
                row.kind,
                row.expired_on.isoformat(),
                row.lapsed_days,
            )
            for row in report.rows
        ],
        headings=["Carer", "Document", "Ran out", "Lapsed"],
        empty="No carer document has run out as of that day.",
        total=(
            f"{report.documents} documents have run out for {report.carers} carers as of "
            f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
        ),
        display_rows=[
            [
                row.carer_reference,
                label(row.kind),
                row.expired_on.isoformat(),
                f"{row.lapsed_days}d",
            ]
            for row in report.rows
        ],
    )
