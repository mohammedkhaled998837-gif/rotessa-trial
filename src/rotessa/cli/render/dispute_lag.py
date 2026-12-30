"""How long a funder's query takes to settle, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_lag import DisputeLag


def dispute_lag_text(report: DisputeLag) -> str:
    """Each settled dispute, how long it was open and what it held up."""
    body = listing(
        report.rows,
        "No dispute settled in the window.",
        ["Invoice", "Opened", "Settled", "Days", "Held", "Outcome"],
        lambda row: [
            row.invoice_number,
            row.opened_on.isoformat(),
            row.resolved_on.isoformat(),
            str(row.days),
            money(row.amount_cents),
            row.outcome,
        ],
    )
    middle = report.median_days
    return (
        f"{body}\n  {len(report.rows)} disputes settled after "
        f"{'-' if middle is None else f'{middle} days'} in the middle, "
        f"{money(report.amount_cents)} held while they sat"
    )


def dispute_lag_csv(report: DisputeLag) -> str:
    """The same rows as a file, one dispute each."""
    return csv_text(
        ["invoice_number", "amount_cents", "opened_on", "resolved_on", "days", "outcome"],
        [
            [
                row.invoice_number,
                str(row.amount_cents),
                row.opened_on.isoformat(),
                row.resolved_on.isoformat(),
                str(row.days),
                row.outcome,
            ]
            for row in report.rows
        ],
    )
