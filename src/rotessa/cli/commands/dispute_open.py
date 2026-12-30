"""The handler for the invoices held in open queries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_open as view_render
from rotessa.domain import dispute_open as open_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute open report."""
    parser = actions.add_parser(
        "dispute-open", help="which invoices are held in an open query, and for how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_dispute_open)


def handle_dispute_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.dispute_open(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "invoice_number": row.invoice_number,
                "reason": row.reason,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "open_days": row.open_days,
            }
            for row in report.rows
        ],
        view_render.dispute_open_csv(report) if args.csv else view_render.dispute_open_text(report),
    )
    return 0
