"""Pay lines that pay for nothing, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_line_no_visits import PayLineNoVisits


def pay_line_no_visits_text(report: PayLineNoVisits) -> str:
    """The earliest period first."""
    body = listing(
        report.rows,
        "Every pay line pays for visits that were worked.",
        ["Carer", "From", "To", "Amount"],
        lambda row: [
            row.carer_reference,
            row.period_start.isoformat(),
            row.period_end.isoformat(),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.lines} pay lines worth {money(report.amount_cents)} across "
        f"{report.carers} carers pay for no visits at all"
    )


def pay_line_no_visits_csv(report: PayLineNoVisits) -> str:
    """The same rows as a file."""
    return csv_text(
        ["pay_line_id", "carer_reference", "period_start", "period_end", "amount"],
        [
            [
                row.pay_line_id,
                row.carer_reference,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                f"{row.amount_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
