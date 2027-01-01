"""Collection by funder, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_collection import FunderCollectionReport


def funder_collection_table(report: FunderCollectionReport) -> ReportTable:
    """Each funder's billing, the money back and the share it came to."""
    return ReportTable(
        fields=["funder", "issued_cents", "collected_cents", "share_bp"],
        rows=[
            (
                row.funder_reference,
                row.issued_cents,
                row.collected_cents,
                row.share_bp,
            )
            for row in report.funders
        ],
        headings=["Funder", "Issued", "Collected", "Share"],
        empty="No billing or receipts in the window.",
        total=(
            f"{money(report.collected_cents)} collected against {money(report.issued_cents)} issued"
        ),
        display_rows=[
            [
                row.funder_reference,
                money(row.issued_cents),
                money(row.collected_cents),
                f"{row.share_bp / 100:.1f}%",
            ]
            for row in report.funders
        ],
    )
