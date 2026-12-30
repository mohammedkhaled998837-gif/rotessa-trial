"""The handler for the invoice lines that bill nothing."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_zero_lines as view_render
from rotessa.domain import invoice_zero_lines as empty_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the empty invoice line report."""
    parser = actions.add_parser("invoice-zero-lines", help="which invoice lines bill nothing")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_zero_lines)


def handle_invoice_zero_lines(ctx: CliContext, args: argparse.Namespace) -> int:
    report = empty_rules.invoice_zero_lines(ctx.database)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "client_reference": row.client_reference,
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_zero_lines_csv(report)
        if args.csv
        else view_render.invoice_zero_lines_text(report),
    )
    return 0
