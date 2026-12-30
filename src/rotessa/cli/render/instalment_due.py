"""What the schedules put down for each month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.instalment_due import InstalmentDue


def instalment_due_text(report: InstalmentDue) -> str:
    """The months of the window and what falls due in each."""
    body = listing(
        report.months,
        "No instalment falls due in the window.",
        ["Month", "Instalments", "Invoices", "Due", "A part"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.instalments),
            str(month.invoices),
            money(month.amount_cents),
            "-" if month.average_cents is None else money(month.average_cents),
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} falls due across the window"


def instalment_due_csv(report: InstalmentDue) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "instalments", "invoices", "amount_cents", "average_cents"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.instalments),
                str(month.invoices),
                str(month.amount_cents),
                "" if month.average_cents is None else str(month.average_cents),
            ]
            for month in report.months
        ],
    )
