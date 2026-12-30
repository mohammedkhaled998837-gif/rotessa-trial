"""The handler for invoices whose lines add up to too much."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_over_total as view_render
from rotessa.domain import invoice_line_over_total as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice line over total report."""
    parser = common.add_window(
        actions,
        "invoice-line-over-total",
        "which invoices bill more on their lines than their total",
        handle_invoice_line_over_total,
    )
    common.add_csv(parser)


def handle_invoice_line_over_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.invoice_line_over_total(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "billed_cents": row.billed_cents,
                "excess_cents": row.excess_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_line_over_total_csv(report)
        if args.csv
        else view_render.invoice_line_over_total_text(report),
    )
    return 0
