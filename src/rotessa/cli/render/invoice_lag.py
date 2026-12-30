"""How long a period waits to be billed, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_lag import FunderLag, InvoiceLag


def invoice_lag_text(lag: InvoiceLag) -> str:
    """Each funder's invoices with the days their periods waited, slowest first."""
    body = listing(
        lag.funders,
        "No invoices were issued in the window.",
        ["Funder", "Invoices", "Average days", "Slowest"],
        lambda funder: [
            funder.funder_reference,
            str(funder.invoices),
            str(funder.average_days),
            str(funder.slowest_days),
        ],
    )
    return (
        f"{body}\n  {lag.average_days} days on average, {lag.slowest_days} at the worst; "
        f"{lag.drafts} draft(s) still waiting"
    )


def invoice_lag_csv(funders: Sequence[FunderLag]) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "invoices", "average_days", "slowest_days"],
        [
            [
                funder.funder_reference,
                str(funder.invoices),
                str(funder.average_days),
                str(funder.slowest_days),
            ]
            for funder in funders
        ],
    )
