"""The range of pay rates inside each kind of contract, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_spread import PaySpread


def pay_spread_text(report: PaySpread) -> str:
    """Each kind of contract, its range of pay and how wide it runs."""
    body = listing(
        report.rows,
        "No carers on the books.",
        ["Contract", "Carers", "Lowest", "Median", "Highest", "Spread"],
        lambda row: [
            row.employment,
            str(row.carers),
            money(row.lowest_cents),
            money(row.median_cents),
            money(row.highest_cents),
            f"{money(row.spread_cents)} ({percent(row.spread_bp)})",
        ],
    )
    return f"{body}\n  {report.carers} carers across {len(report.rows)} kinds of contract"


def pay_spread_csv(report: PaySpread) -> str:
    """The same rows as a file, one kind of contract each."""
    return csv_text(
        [
            "employment",
            "carers",
            "lowest_cents",
            "median_cents",
            "highest_cents",
            "spread_cents",
            "spread_bp",
        ],
        [
            [
                row.employment,
                str(row.carers),
                str(row.lowest_cents),
                str(row.median_cents),
                str(row.highest_cents),
                str(row.spread_cents),
                str(row.spread_bp),
            ]
            for row in report.rows
        ],
    )
