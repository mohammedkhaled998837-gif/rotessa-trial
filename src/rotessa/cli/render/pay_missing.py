"""Carers left off a pay run, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_missing import PayMissing


def pay_missing_table(report: PayMissing) -> ReportTable:
    """The most hours first."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "visits", "minutes"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.visits,
                row.minutes,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Visits", "Minutes"],
        empty="Every carer with delivered care is on a pay run.",
        total=(f"{report.carers} carers have no pay line, {report.minutes} minutes of care"),
    )
