"""How concentrated the wage bill is, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_concentration import PayConcentration


def pay_concentration_text(report: PayConcentration) -> str:
    """Each carer's pay and its share of the window's wage bill."""
    body = listing(
        report.carers,
        "No pay in the window.",
        ["Carer", "Name", "Runs", "Hours", "Pay", "Share"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.lines),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.amount_cents),
            f"{report.share_bp(row) / 100:.1f}%",
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} of pay across {len(report.carers)} carers"


def pay_concentration_csv(report: PayConcentration) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "runs", "minutes", "amount_cents", "share_bp"],
        [
            [
                row.carer_reference,
                row.carer_name,
                str(row.lines),
                str(row.minutes),
                str(row.amount_cents),
                str(report.share_bp(row)),
            ]
            for row in report.carers
        ],
    )
