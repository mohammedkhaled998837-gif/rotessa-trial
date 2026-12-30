"""The handler for how close each contract is to its arrears limit."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import arrears_headroom as view_render
from rotessa.domain import arrears_headroom as arrears_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the arrears headroom report."""
    parser = actions.add_parser(
        "arrears-headroom", help="how close each contract is to the arrears it has agreed to"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_arrears_headroom)


def handle_arrears_headroom(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = arrears_rules.arrears_headroom(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "arrears_limit_cents": row.arrears_limit_cents,
                "overdue_cents": row.overdue_cents,
                "headroom_cents": row.headroom_cents,
                "at_limit": row.at_limit,
            }
            for row in report.rows
        ],
        view_render.arrears_headroom_csv(report)
        if args.csv
        else view_render.arrears_headroom_text(report),
    )
    return 0
