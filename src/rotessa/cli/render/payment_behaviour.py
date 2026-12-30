"""Whether a funder pays early, on time or late, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_behaviour import FunderBehaviour


def payment_behaviour_text(rows: Sequence[FunderBehaviour]) -> str:
    """Each funder's settled invoices, the latest payer first."""
    body = listing(
        rows,
        "No invoice issued in the window has been paid off yet.",
        ["Funder", "Settled", "Early", "On time", "Late", "Average days", "Late"],
        lambda row: [
            row.funder_reference,
            str(row.settled),
            str(row.early),
            str(row.on_time),
            str(row.late),
            str(row.average_days),
            f"{row.late_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {sum(row.settled for row in rows)} invoices settled"


def payment_behaviour_csv(rows: Sequence[FunderBehaviour]) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "settled", "early", "on_time", "late", "average_days", "late_percent"],
        [
            [
                row.funder_reference,
                str(row.settled),
                str(row.early),
                str(row.on_time),
                str(row.late),
                str(row.average_days),
                f"{row.late_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
