"""Invoices billing past a contract's end, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_after_contract import InvoiceAfterContractReport


def invoice_after_contract_text(report: InvoiceAfterContractReport) -> str:
    """Wholly unfunded invoices first, then the largest."""
    body = listing(
        report.rows,
        "No invoice bills a period its contract no longer covers.",
        ["Invoice", "Funder", "State", "Period", "Contract ended", "Days after", "Total"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.state,
            f"{row.period_start.isoformat()} to {row.period_end.isoformat()}",
            row.ends_on.isoformat(),
            str(row.days_after),
            f"{row.total_cents / 100:.2f}",
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices worth {report.total_cents / 100:.2f} bill past "
        f"the end of their contract, {report.wholly_unfunded} of them entirely"
    )


def invoice_after_contract_csv(report: InvoiceAfterContractReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "state",
            "period_start",
            "period_end",
            "ends_on",
            "days_after",
            "total_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.state,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_after),
                str(row.total_cents),
            ]
            for row in report.rows
        ],
    )
