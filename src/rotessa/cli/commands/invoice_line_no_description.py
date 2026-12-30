"""The handler for the invoice lines that describe nothing."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_no_description as view_render
from rotessa.domain import invoice_line_no_description as description_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the undescribed invoice line report."""
    parser = actions.add_parser(
        "invoice-line-no-description", help="which invoice lines describe nothing"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_line_no_description)


def handle_invoice_line_no_description(ctx: CliContext, args: argparse.Namespace) -> int:
    report = description_rules.invoice_line_no_description(ctx.database)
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
        view_render.invoice_line_no_description_csv(report)
        if args.csv
        else view_render.invoice_line_no_description_text(report),
    )
    return 0
