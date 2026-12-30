"""The handler for what the invoices charged in tax."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_tax as view_render
from rotessa.domain import invoice_tax as tax_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice tax report."""
    parser = common.add_window(
        actions,
        "invoice-tax",
        "what the invoices charged in tax, month by month",
        handle_invoice_tax,
    )
    common.add_csv(parser)


def handle_invoice_tax(ctx: CliContext, args: argparse.Namespace) -> int:
    report = tax_rules.invoice_tax(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "invoices": month.invoices,
                "subtotal_cents": month.subtotal_cents,
                "tax_cents": month.tax_cents,
                "total_cents": month.total_cents,
                "tax_bp": month.tax_bp,
            }
            for month in report.months
        ],
        view_render.invoice_tax_csv(report) if args.csv else view_render.invoice_tax_text(report),
    )
    return 0
