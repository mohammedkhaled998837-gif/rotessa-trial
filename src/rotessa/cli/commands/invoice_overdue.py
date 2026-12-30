"""The handler for the invoices past their due day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_overdue as view_render
from rotessa.domain import invoice_overdue as overdue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice overdue report."""
    parser = actions.add_parser(
        "invoice-overdue", help="which invoices are past their due day, and by how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_overdue)


def handle_invoice_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.invoice_overdue(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "due_on": row.due_on.isoformat(),
                "due_cents": row.due_cents,
                "days_late": row.days_late,
            }
            for row in report.rows
        ],
        view_render.invoice_overdue_csv(report)
        if args.csv
        else view_render.invoice_overdue_text(report),
    )
    return 0
