"""The handler for the clients with no postcode."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_postcode as view_render
from rotessa.domain import client_no_postcode as postcode_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client no postcode report."""
    parser = actions.add_parser(
        "client-no-postcode", help="which active clients have an address with no postcode"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_no_postcode)


def handle_client_no_postcode(ctx: CliContext, args: argparse.Namespace) -> int:
    report = postcode_rules.client_no_postcode(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "address_line1": row.address_line1,
                "city": row.city,
            }
            for row in report.rows
        ],
        view_render.client_no_postcode_csv(report)
        if args.csv
        else view_render.client_no_postcode_text(report),
    )
    return 0
