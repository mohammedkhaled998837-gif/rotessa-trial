"""Paid pay lines with no reference, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_no_reference import PayNoReference


def pay_no_reference_text(report: PayNoReference) -> str:
    """The oldest payment first."""
    body = listing(
        report.rows,
        "Every paid line names the payment that settled it.",
        ["Carer", "Name", "Period", "Paid", "Money"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.period,
            row.paid_on.isoformat(),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.lines} paid lines carry no reference, "
        f"{money(report.amount_cents)} unaccounted"
    )


def pay_no_reference_csv(report: PayNoReference) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "period_start",
            "period_end",
            "paid_on",
            "amount_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                row.paid_on.isoformat(),
                str(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
