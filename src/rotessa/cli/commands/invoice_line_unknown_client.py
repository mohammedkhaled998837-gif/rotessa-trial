"""The handler for the invoice lines naming nobody."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_unknown_client as view_render
from rotessa.domain import invoice_line_unknown_client as client_rules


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


register = common.report(
    "invoice-line-unknown-client",
    "which invoice lines name a client reference nobody owns",
    handle_invoice_line_unknown_client,
)
