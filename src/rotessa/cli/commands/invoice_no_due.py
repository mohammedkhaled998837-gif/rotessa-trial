"""The handler for the invoices with no due date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_no_due as view_render
from rotessa.domain import invoice_no_due as due_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice no due report."""
    parser = actions.add_parser("invoice-no-due", help="which invoices carry no due date")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_no_due)


def handle_invoice_no_due(ctx: CliContext, args: argparse.Namespace) -> int:
    report = due_rules.invoice_no_due(ctx.database)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "issued_on": None if row.issued_on is None else row.issued_on.isoformat(),
                "total_cents": row.total_cents,
                "outstanding_cents": row.outstanding_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_no_due_csv(report)
        if args.csv
        else view_render.invoice_no_due_text(report),
    )
    return 0
