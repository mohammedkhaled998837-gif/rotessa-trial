"""The handler for the invoice lines naming nobody."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_unknown_client as view_render
from rotessa.domain import invoice_line_unknown_client as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice line unknown client report."""
    parser = actions.add_parser(
        "invoice-line-unknown-client",
        help="which invoice lines name a client reference nobody owns",
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_line_unknown_client)


def handle_invoice_line_unknown_client(ctx: CliContext, args: argparse.Namespace) -> int:
    report = client_rules.invoice_line_unknown_client(ctx.database)
    ctx.emit(
        [
            {
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "client_reference": row.client_reference,
                "description": row.description,
                "amount_cents": row.amount_cents,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.invoice_line_unknown_client_csv(report)
        if args.csv
        else view_render.invoice_line_unknown_client_text(report),
    )
    return 0
