"""The handler for the clients missing an address or access notes."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_address as view_render
from rotessa.domain import client_no_address as address_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client no address report."""
    parser = actions.add_parser(
        "client-no-address", help="which active clients have no address or access notes"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_no_address)


def handle_client_no_address(ctx: CliContext, args: argparse.Namespace) -> int:
    report = address_rules.client_no_address(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "has_address": row.has_address,
                "has_access_notes": row.has_access_notes,
            }
            for row in report.rows
        ],
        view_render.client_no_address_csv(report)
        if args.csv
        else view_render.client_no_address_text(report),
    )
    return 0
