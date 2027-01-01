"""How long each carer has been on the books, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_tenure import CarerTenure


def carer_tenure_table(report: CarerTenure) -> ReportTable:
    """Each carer's stay, the care they delivered and what it cost."""
    return ReportTable(
        fields=[
            "carer_reference",
            "carer_name",
            "status",
            "joined_on",
            "months",
            "delivered_minutes",
            "pay_cents",
        ],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.status,
                row.joined_on.isoformat(),
                row.months,
                row.delivered_minutes,
                row.pay_cents,
            )
            for row in report.rows
        ],
        headings=["Carer", "Status", "Joined", "Months", "Hours", "Pay"],
        empty="No carers on the books.",
        total=(
            f"{len(report.active)} carers on the books, a median of "
            f"{report.median_months} months; {len(report.leavers)} have left, a median stay of "
            f"{report.leaver_median_months} months"
        ),
        display_rows=[
            [
                f"{row.carer_name} ({row.carer_reference})",
                row.status,
                row.joined_on.isoformat(),
                str(row.months),
                signed_hours(row.delivered_minutes),
                money(row.pay_cents),
            ]
            for row in report.rows
        ],
    )
