"""The handler for invoices whose lines claim too many minutes."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_minutes_over_total as view_render
from rotessa.domain import invoice_line_minutes_over_total as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice line minutes over total report."""
    parser = common.add_window(
        actions,
        "invoice-line-minutes-over-total",
        "which invoices bill more minutes on their lines than they carry",
        handle_invoice_line_minutes_over_total,
    )
    common.add_csv(parser)


def handle_invoice_line_minutes_over_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.invoice_line_minutes_over_total(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "minutes_billed": row.minutes_billed,
                "on_the_lines": row.on_the_lines,
                "excess_minutes": row.excess_minutes,
            }
            for row in report.rows
        ],
        view_render.invoice_line_minutes_over_total_csv(report)
        if args.csv
        else view_render.invoice_line_minutes_over_total_text(report),
    )
    return 0
