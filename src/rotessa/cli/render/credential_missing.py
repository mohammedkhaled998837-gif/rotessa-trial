"""Carers missing a document, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.credential_missing import CredentialMissing
from rotessa.domain.credentials import label


def _share(value: float | None) -> str:
    """A share of the active carers, or a dash when nobody is on the books."""
    return "-" if value is None else f"{value:.0%}"


def credential_missing_table(report: CredentialMissing) -> ReportTable:
    """Every active carer with no document of the kind asked for."""
    return ReportTable(
        fields=["carer_reference"],
        rows=[(row.carer_reference,) for row in report.rows],
        headings=["Carer"],
        empty=f"Every active carer has a {label(report.kind)} on record.",
        total=(
            f"{report.carers} of {report.carers_on_books} active carers have no "
            f"{label(report.kind)} on record ({_share(report.share)} of the books)"
        ),
    )
