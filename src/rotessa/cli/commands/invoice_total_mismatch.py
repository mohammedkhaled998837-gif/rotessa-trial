"""The handler for invoices that do not add up to their own total."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_total_mismatch as view_render
from rotessa.domain import invoice_total_mismatch as total_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice total mismatch report."""
    parser = common.add_window(
        actions,
        "invoice-total-mismatch",
        "which invoices do not add up to their own total",
        handle_invoice_total_mismatch,
    )
    common.add_csv(parser)


def handle_invoice_total_mismatch(ctx: CliContext, args: argparse.Namespace) -> int:
    """Print the invoices that do not add up, and fail when there are any."""
    report = total_rules.invoice_total_mismatch(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "number": row.number,
                "subtotal_cents": row.subtotal_cents,
                "lines_total_cents": row.lines_total_cents,
                "tax_cents": row.tax_cents,
                "retained_cents": row.retained_cents,
                "total_cents": row.total_cents,
                "difference_cents": row.difference_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_total_mismatch_csv(report)
        if args.csv
        else view_render.invoice_total_mismatch_text(report),
    )
    return 1 if report.rows else 0
