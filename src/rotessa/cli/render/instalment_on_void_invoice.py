"""Instalments still scheduled on a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.instalment_on_void_invoice import InstalmentOnVoidInvoiceReport


def instalment_on_void_invoice_table(report: InstalmentOnVoidInvoiceReport) -> ReportTable:
    """By the day the instalment falls due."""
    return ReportTable(
        fields=[
            "instalment_id",
            "number",
            "funder_reference",
            "sequence",
            "amount_cents",
            "due_on",
        ],
        rows=[
            (
                row.instalment_id,
                row.number,
                row.funder_reference,
                row.sequence,
                row.amount_cents,
                row.due_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Due", "Invoice", "Funder", "Part", "Amount"],
        empty="No instalment is scheduled against a void invoice.",
        total=(
            f"{report.instalments} instalments worth {money(report.amount_cents)} are still "
            "scheduled on an invoice that was voided"
        ),
        display_rows=[
            [
                row.due_on.isoformat(),
                row.number,
                row.funder_reference,
                str(row.sequence),
                money(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
