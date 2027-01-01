"""Active carers with no credential, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_none import CredentialNone


def credential_none_table(report: CredentialNone) -> ReportTable:
    """By reference."""
    return ReportTable(
        fields=["carer_reference", "carer_name"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name"],
        empty="Every active carer holds a credential.",
        total=(
            f"{report.carers} of {report.active_carers} active carers hold no "
            f"credential ({report.share}%)"
        ),
    )
