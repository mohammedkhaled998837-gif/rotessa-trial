"""Invoice lines naming nobody, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_unknown_client import InvoiceLineUnknownClient


def invoice_line_unknown_client_text(report: InvoiceLineUnknownClient) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice line names a client the office has a record for.",
        ["Invoice", "Funder", "Reference", "Description", "Amount", "State"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.client_reference,
            row.description,
            money(row.amount_cents),
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.lines} invoice lines worth {money(report.amount_cents)} name "
        f"{report.references} client references nobody owns"
    )


def invoice_line_unknown_client_csv(report: InvoiceLineUnknownClient) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_reference",
            "funder_reference",
            "client_reference",
            "description",
            "amount",
            "state",
        ],
        [
            [
                row.invoice_reference,
                row.funder_reference,
                row.client_reference,
                row.description,
                f"{row.amount_cents / 100:.2f}",
                row.state,
            ]
            for row in report.rows
        ],
    )
