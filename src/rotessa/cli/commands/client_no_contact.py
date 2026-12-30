"""The handler for the clients with nobody to ring."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_contact as view_render
from rotessa.domain import client_no_contact as contact_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client no contact report."""
    parser = actions.add_parser(
        "client-no-contact", help="which active clients have no emergency contact"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_client_no_contact)


def handle_client_no_contact(ctx: CliContext, args: argparse.Namespace) -> int:
    report = contact_rules.client_no_contact(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "contacts": row.contacts,
            }
            for row in report.rows
        ],
        view_render.client_no_contact_csv(report)
        if args.csv
        else view_render.client_no_contact_text(report),
    )
    return 0
