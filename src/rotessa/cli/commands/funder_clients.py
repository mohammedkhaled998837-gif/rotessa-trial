"""The handler for how many clients each contract carries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_clients as view_render
from rotessa.domain import funder_clients as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder clients report."""
    parser = actions.add_parser(
        "funder-clients", help="how many clients each contract carries, and what they are worth"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_funder_clients)


def handle_funder_clients(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = client_rules.funder_clients(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "clients": row.clients,
                "weekly_minutes": row.weekly_minutes,
                "weekly_value_cents": row.weekly_value_cents,
                "average_weekly_value_cents": row.average_weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.funder_clients_csv(report)
        if args.csv
        else view_render.funder_clients_text(report),
    )
    return 0
