"""Paid pay lines with no reference, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_no_reference import PayNoReference


def pay_no_reference_table(report: PayNoReference) -> ReportTable:
    """The oldest payment first."""
    return ReportTable(
        fields=[
            "carer_reference",
            "carer_name",
            "period_start",
            "period_end",
            "paid_on",
            "amount_cents",
        ],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                row.paid_on.isoformat(),
                row.amount_cents,
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Period", "Paid", "Money"],
        empty="Every paid line names the payment that settled it.",
        total=(
            f"{report.lines} paid lines carry no reference, "
            f"{money(report.amount_cents)} unaccounted"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                row.period,
                row.paid_on.isoformat(),
                money(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
