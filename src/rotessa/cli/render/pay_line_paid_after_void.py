"""Pay lines voided and still paid."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_line_paid_after_void import PayLinePaidAfterVoidReport


def pay_line_paid_after_void_text(report: PayLinePaidAfterVoidReport) -> str:
    """By the start of the pay period."""
    body = listing(
        report.rows,
        "No voided pay line is paid.",
        ["Period", "Carer", "Amount", "Paid", "Void reason"],
        lambda row: [
            row.period_start.isoformat(),
            row.carer_reference,
            money(row.amount_cents),
            row.paid_on.isoformat(),
            row.void_reason or "-",
        ],
    )
    return (
        f"{body}\n  {report.lines} voided pay lines worth {money(report.amount_cents)} across "
        f"{report.carers} carers record the money as paid"
    )


def pay_line_paid_after_void_csv(report: PayLinePaidAfterVoidReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["pay_line_id", "carer_reference", "period_start", "period_end", "amount_cents", "paid_on"],
        [
            [
                row.pay_line_id,
                row.carer_reference,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                str(row.amount_cents),
                row.paid_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
