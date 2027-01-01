"""The handler for invoices that do not add up to their own total."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_total_mismatch as view_render
from rotessa.domain import invoice_total_mismatch as total_rules


def handle_invoice_total_mismatch(ctx: CliContext, args: argparse.Namespace) -> int:
    """Print the invoices that do not add up, and fail when there are any."""
    report = total_rules.invoice_total_mismatch(ctx.database, start=args.start, end=args.end)
    common.emit_table(ctx, args, view_render.invoice_total_mismatch_table(report))
    return 1 if report.rows else 0


register = common.report(
    "invoice-total-mismatch",
    "which invoices do not add up to their own total",
    handle_invoice_total_mismatch,
    dates="window",
)
