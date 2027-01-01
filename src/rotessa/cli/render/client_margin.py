"""What each client makes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_margin import ClientMarginReport


def client_margin_table(report: ClientMarginReport) -> ReportTable:
    """Each client's billing, the pay their care took and the margin between them."""
    return ReportTable(
        fields=["client", "name", "billed_cents", "pay_cents", "margin_cents", "margin_bp"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.billed_cents,
                row.pay_cents,
                row.margin_cents,
                row.margin_bp,
            )
            for row in report.clients
        ],
        headings=["Client", "Name", "Billed", "Pay", "Margin", "Margin share"],
        empty="No billing or delivered care in the window.",
        total=(
            f"{money(report.billed_cents)} billed, {money(report.pay_cents)} of pay, "
            f"{money(report.margin_cents)} margin"
        ),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                money(row.billed_cents),
                money(row.pay_cents),
                money(row.margin_cents),
                f"{row.margin_bp / 100:.1f}%",
            ]
            for row in report.clients
        ],
    )
