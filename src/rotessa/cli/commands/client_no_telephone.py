"""The handler for the clients with no number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_telephone as view_render
from rotessa.domain import client_no_telephone as phone_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client no telephone report."""
    parser = actions.add_parser(
        "client-no-telephone", help="which active clients have no telephone number"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_no_telephone)


def handle_client_no_telephone(ctx: CliContext, args: argparse.Namespace) -> int:
    report = phone_rules.client_no_telephone(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
            }
            for row in report.rows
        ],
        view_render.client_no_telephone_csv(report)
        if args.csv
        else view_render.client_no_telephone_text(report),
    )
    return 0
