"""The handler for the size of the invoices issued."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_size as view_render
from rotessa.domain import invoice_size as size_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice size report."""
    parser = common.add_window(
        actions, "invoice-size", "how the invoices issued are shaped", handle_invoice_size
    )
    common.add_csv(parser)


def handle_invoice_size(ctx: CliContext, args: argparse.Namespace) -> int:
    report = size_rules.invoice_size(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "invoices": month.invoices,
                "billed_cents": month.billed_cents,
                "average_cents": month.average_cents,
                "largest_cents": month.largest_cents,
            }
            for month in report.months
        ],
        view_render.invoice_size_csv(report) if args.csv else view_render.invoice_size_text(report),
    )
    return 0
