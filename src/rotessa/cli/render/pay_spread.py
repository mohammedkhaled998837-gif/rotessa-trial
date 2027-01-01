"""The range of pay rates inside each kind of contract, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_spread import PaySpread


def pay_spread_table(report: PaySpread) -> ReportTable:
    """Each kind of contract, its range of pay and how wide it runs."""
    return ReportTable(
        fields=[
            "employment",
            "carers",
            "lowest_cents",
            "median_cents",
            "highest_cents",
            "spread_cents",
            "spread_bp",
        ],
        rows=[
            (
                row.employment,
                row.carers,
                row.lowest_cents,
                row.median_cents,
                row.highest_cents,
                row.spread_cents,
                row.spread_bp,
            )
            for row in report.rows
        ],
        headings=["Contract", "Carers", "Lowest", "Median", "Highest", "Spread"],
        empty="No carers on the books.",
        total=(f"{report.carers} carers across {len(report.rows)} kinds of contract"),
        display_rows=[
            [
                row.employment,
                str(row.carers),
                money(row.lowest_cents),
                money(row.median_cents),
                money(row.highest_cents),
                f"{money(row.spread_cents)} ({percent(row.spread_bp)})",
            ]
            for row in report.rows
        ],
    )
