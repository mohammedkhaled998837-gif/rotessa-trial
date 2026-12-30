"""The handler for the funders with no weekly cap."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_no_cap as view_render
from rotessa.domain import funder_no_cap as cap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder no cap report."""
    parser = actions.add_parser("funder-no-cap", help="which funders have no weekly cap")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_funder_no_cap)


def handle_funder_no_cap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = cap_rules.funder_no_cap(ctx.database, as_of=ctx.clock.today())
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "clients": row.clients,
            }
            for row in report.rows
        ],
        view_render.funder_no_cap_csv(report)
        if args.csv
        else view_render.funder_no_cap_text(report),
    )
    return 0
