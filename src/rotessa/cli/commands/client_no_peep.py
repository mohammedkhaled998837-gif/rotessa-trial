"""The handler for the active clients with no evacuation plan."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_peep as view_render
from rotessa.domain import client_no_peep as peep_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client no peep report."""
    parser = actions.add_parser(
        "client-no-peep", help="which active clients have no evacuation plan"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_no_peep)


def handle_client_no_peep(ctx: CliContext, args: argparse.Namespace) -> int:
    report = peep_rules.client_no_peep(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
            }
            for row in report.rows
        ],
        view_render.client_no_peep_csv(report)
        if args.csv
        else view_render.client_no_peep_text(report),
    )
    return 0
