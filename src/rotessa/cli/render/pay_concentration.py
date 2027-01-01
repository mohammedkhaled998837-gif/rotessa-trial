"""How concentrated the wage bill is, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_concentration import PayConcentration


def pay_concentration_table(report: PayConcentration) -> ReportTable:
    """Each carer's pay and its share of the window's wage bill."""
    return ReportTable(
        fields=["carer", "name", "runs", "minutes", "amount_cents", "share_bp"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.lines,
                row.minutes,
                row.amount_cents,
                report.share_bp(row),
            )
            for row in report.carers
        ],
        headings=["Carer", "Name", "Runs", "Hours", "Pay", "Share"],
        empty="No pay in the window.",
        total=(f"{money(report.amount_cents)} of pay across {len(report.carers)} carers"),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                str(row.lines),
                signed_hours(row.minutes),
                money(row.amount_cents),
                f"{report.share_bp(row) / 100:.1f}%",
            ]
            for row in report.carers
        ],
    )
